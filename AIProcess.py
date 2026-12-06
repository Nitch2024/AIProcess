#!/usr/bin/env python3
#coding: utf-8

import sys
import os
import re
import tempfile
import subprocess
import time
from functools import partial

import gi
gi.require_version('Gimp', '3.0')
gi.require_version('GimpUi', '3.0')

from gi.repository import Gimp, GimpUi, GObject, GLib, Gio, Gtk

info = {'python-fu-AIScale-RealSR': {'MenuLabel': 'RealSR', 'dir': "realsr-ncnn-vulkan-20220728-windows", 'exe': "realsr-ncnn-vulkan.exe"},
        'python-fu-AIScale-Waifu2x': {'MenuLabel': 'Waifu2x', 'dir': "waifu2x-ncnn-vulkan-20250504-windows", 'exe': "waifu2x-ncnn-vulkan.exe"},
        'python-fu-AIScale-RealCUGAN': {'MenuLabel': 'RealCUGAN', 'dir': "realcugan-ncnn-vulkan-20220728-windows", 'exe': "realcugan-ncnn-vulkan.exe"},
        'python-fu-AIScale-RealESRGAN': {'MenuLabel': 'RealESRGAN', 'dir': "realesrgan-ncnn-vulkan-v0.2.0-windows", 'exe': "realesrgan-ncnn-vulkan.exe"},
        'python-fu-AIScale-SRMD': {'MenuLabel': 'SRMD', 'dir': "srmd-ncnn-vulkan-20220728-windows", 'exe': "srmd-ncnn-vulkan.exe" },
        'python-fu-AIScale-Steppe': {'MenuLabel': 'Steppe x2', 'dir': 'Steppe', 'exe': 'sd-cli.exe'},
        'python-fu-AIScale-Kandinsky': {'MenuLabel': 'Kandinsky ImageSR 2.0', 'dir': 'Kandinsky', 'exe': 'sd-cli.exe'},
        'python-fu-AIDenoise-RealSR': {'MenuLabel': 'RealSR', 'dir': "realsr-ncnn-vulkan-20220728-windows", 'exe': "realsr-ncnn-vulkan.exe"},
        'python-fu-AIDenoise-Waifu2x': {'MenuLabel': 'Waifu2x', 'dir': "waifu2x-ncnn-vulkan-20250504-windows", 'exe': "waifu2x-ncnn-vulkan.exe"},
        'python-fu-AIDenoise-RealCUGAN': {'MenuLabel': 'RealCUGAN', 'dir': "realcugan-ncnn-vulkan-20220728-windows", 'exe': "realcugan-ncnn-vulkan.exe"},
        'python-fu-AIDenoise-RealESRGAN': {'MenuLabel': 'RealESRGAN', 'dir': "realesrgan-ncnn-vulkan-v0.2.0-windows", 'exe': "realesrgan-ncnn-vulkan.exe"},
        'python-fu-AIDenoise-SRMD': {'MenuLabel': 'SRMD', 'dir': "srmd-ncnn-vulkan-20220728-windows", 'exe': "srmd-ncnn-vulkan.exe" }  }

STEPPE_MODELS = {
    'wan-200m': ('Wan 200M', 'steppe_wan_2_1_200M_1step', 'wan_2.1_vae'),
    'wan-20m': ('Wan 20M lite', 'steppe_wan_2_1_20M_1step', 'wan_2.1_vae'),
    'flux2-200m': ('Flux.2 200M', 'steppe_flux_2_200M_1step', 'flux2-vae'),
    'flux2-20m': ('Flux.2 20M lite', 'steppe_flux_2_20M_1step', 'flux2-vae'),
}
SD_PROGRESS = re.compile(r'^\s*\|([#=> ]*)\|\s*(\d+)\s*/\s*(\d+)')
NCNN_PROGRESS = re.compile(r'^\s*(\d+(?:\.\d+)?)%\s*$')
LINE_END = re.compile(rb'[\r\n]')


class UpscaleProgress:
    def __init__(self, diffusion):
        self.diffusion = diffusion
        self.fraction = 0.08
        self.compute_stage = 0
        self.in_compute_stage = False
        self.pending = b''

    def feed(self, chunk):
        # Both runtimes redraw their console lines with carriage returns.
        *lines, self.pending = LINE_END.split(self.pending + chunk)
        latest = None
        for raw in lines:
            if not raw:
                continue
            line = raw.decode('utf-8', errors='replace').replace('\x1b[K', '')
            update = self.parse(line)
            if update is not None:
                latest = update
        return latest

    def parse(self, line):
        if not self.diffusion:
            match = NCNN_PROGRESS.match(line)
            if match is None:
                return None
            percent = min(float(match[1]), 100)
            start, end = 0.08, 0.97
            ratio = percent / 100
            label = f'Upscaling ({percent:.0f}%)'
        else:
            match = SD_PROGRESS.match(line)
            if match is None:
                if line.startswith('[I]'):
                    self.in_compute_stage = False
                return None
            bar, count, total = match[1], int(match[2]), int(match[3])
            ratio = min(count / max(total, 1), 1)
            if '#' in bar:
                start, end = (0.08, 0.18) if self.compute_stage == 0 else (0.30, 0.38)
                label = 'Loading model weights'
            else:
                if not self.in_compute_stage:
                    self.compute_stage += 1
                self.in_compute_stage = count < total
                start, end = (0.18, 0.30) if self.compute_stage == 1 else (0.38, 0.97)
                phase = 'Encoding image' if self.compute_stage == 1 else 'Upscaling image'
                label = f'{phase} ({count}/{total})'
        self.fraction = max(self.fraction, start + (end - start) * ratio)
        return self.fraction, label


def add_choice(procedure, name, label, options, default):
    choice = Gimp.Choice.new()
    for index, (key, text) in enumerate(options):
        choice.add(key, index, text, '')
    procedure.add_choice_argument(name, label, label, choice, default, GObject.ParamFlags.READWRITE)


def diffusion_arguments(model, directory, config):
    models = os.path.join(directory, 'models')
    if model == 'python-fu-AIScale-Steppe':
        _, checkpoint, vae = STEPPE_MODELS[config.get_property('checkpoint')]
        weights = os.path.join(models, 'steppe', checkpoint + '.safetensors')
        vae = os.path.join(models, 'vae', vae + '.safetensors')
        tile = config.get_property('tile-size')
        options = [] if tile == 'auto' else ['--upscale-tile-size', tile]
    else:
        models = os.path.join(models, 'kandinsky_image_sr')
        weights = os.path.join(models, 'transformer-Q8_0.gguf')
        vae = os.path.join(models, 'vae.safetensors')
        options = ['--kandinsky-scale', config.get_property('kandinsky-scale'),
                   '--kandinsky-creativity', str(config.get_property('creativity'))]
    return ['-M', 'upscale', '--upscale-model', weights, '--vae', vae, *options], [weights, vae]


def commonProcess(model, procedure, run_mode, image, layers, config, data):
    if run_mode == Gimp.RunMode.INTERACTIVE:
        GimpUi.init(model)
        dialog = GimpUi.ProcedureDialog.new(procedure, config)
        if config.find_property('model') != None:
            radio_frame = dialog.get_widget("model", GimpUi.IntRadioFrame)
            radio_frame.get_children()[0].set_orientation(Gtk.Orientation.HORIZONTAL)
        if config.find_property('noise') != None:
            if 'SRMD' in model:
                storeNoise = GimpUi.IntStore.new(["Off", "0", "1", "2", "3", "4", "5", "6", "7", "8", "9", "10" ])
            else:
                storeNoise = GimpUi.IntStore.new(["Off", "0", "1", "2", "3"])
            widgetNoise = dialog.get_int_radio("noise", storeNoise)
            widgetNoise.get_children()[0].set_orientation(Gtk.Orientation.HORIZONTAL)
            widgetNoise.show()
        if config.find_property('scale') != None:
            storeScale = GimpUi.IntStore.new([ "x2", "x3", "x4" ])
            widgetScale = dialog.get_int_radio("scale", storeScale)
            widgetScale.get_children()[0].set_orientation(Gtk.Orientation.HORIZONTAL)
            widgetScale.show()
        dialog.fill(None)
        dialog.set_position(Gtk.WindowPosition.CENTER)        
        if not dialog.run():
            dialog.destroy()
            return procedure.new_return_values(Gimp.PDBStatusType.CANCEL, GLib.Error())
        dialog.destroy()
    
    directory = os.path.join(os.path.dirname(os.path.realpath(__file__)), info[model]['dir'])
    executable = os.path.join(directory, info[model]['exe'])
    arguments = [executable]
    if info[model]['exe'] == 'sd-cli.exe':
        options, weights = diffusion_arguments(model, directory, config)
        missing = [path for path in [executable, *weights] if not os.path.isfile(path)]
        if missing:
            error = GLib.Error()
            error.message = ("Run install-upscalers.ps1 from the AIProcess folder to install:\n"
                             + "\n".join(missing))
            return procedure.new_return_values(Gimp.PDBStatusType.EXECUTION_ERROR, error)
        arguments.extend(options)

    with tempfile.TemporaryDirectory(prefix='aiprocess-') as temporary:
        try:
            return process_image(model, procedure, image, config, directory, arguments, temporary)
        except (OSError, RuntimeError) as failure:
            error = GLib.Error()
            error.message = str(failure)
            return procedure.new_return_values(Gimp.PDBStatusType.EXECUTION_ERROR, error)
        finally:
            Gimp.progress_end()


def process_image(model, procedure, image, config, directory, arguments, temporary):
    pdb = Gimp.get_pdb()
    Gimp.progress_init("Starting AI processing")
    
    # SAVE IMAGE AS PNG
    Gimp.progress_set_text("Saving image for processing")
    temp_file = os.path.join(temporary, 'input.png')
    export_proc = pdb.lookup_procedure('file-png-export')
    cfg = export_proc.create_config()
    cfg.set_property('run-mode', Gimp.RunMode.NONINTERACTIVE)
    cfg.set_property('image', image)
    cfg.set_property('file', Gio.File.new_for_path(temp_file))
    if export_proc.run(cfg).index(0) != Gimp.PDBStatusType.SUCCESS:
        raise RuntimeError('GIMP could not export the input image.')
    
    # PROCESS PNG
    Gimp.progress_init(f"{info[model]['MenuLabel']}: Starting upscaler")
    Gimp.progress_update(0.08)
    temp_scaled_file = os.path.join(temporary, 'output.png')
    arguments.extend(['-i', temp_file, '-o', temp_scaled_file])
    if config.find_property('model') != None:
        if 'ESRGAN' in model:
            arguments += [ "-n", f"{config.get_property('model')}" ]
        else:
            arguments += [ "-m", f"models-{config.get_property('model')}" ]
    if config.find_property('noise') != None:
        arguments += [ "-n", f"{config.get_property('noise')-1}" ] # CONVERT 0 TO n INTO -1 TO n-1
    if config.find_property('scale') != None:
        arguments += [ "-s", f"{config.get_property('scale')+2}" ] # CONVERT 0 TO 2 INTO 2 TO 4
    if model == 'python-fu-AIDenoise-Waifu2x':
        arguments += [ "-s", "1" ]
        
    progress = UpscaleProgress(info[model]['exe'] == 'sd-cli.exe')
    log_path = os.path.join(temporary, 'process.log')
    with open(log_path, 'wb') as output, open(log_path, 'rb') as feedback:
        with subprocess.Popen(arguments, cwd=directory, stdout=output, stderr=subprocess.STDOUT,
                              creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)) as proc:
            while proc.poll() is None:
                update = progress.feed(feedback.read())
                if update is not None:
                    fraction, label = update
                    Gimp.progress_set_text(f"{info[model]['MenuLabel']}: {label}")
                    Gimp.progress_update(fraction)
                time.sleep(0.1)
        if proc.returncode != 0 or not os.path.isfile(temp_scaled_file):
            output.seek(0, os.SEEK_END)
            feedback.seek(max(output.tell() - 8192, 0))
            log = feedback.read().decode('utf-8', errors='replace')
            raise RuntimeError(f"{info[model]['MenuLabel']} failed (exit code {proc.returncode}).\n{log}")

    # LOAD 
    Gimp.progress_set_text("Loading processed image")
    Gimp.progress_update(0.98)
    load_proc = pdb.lookup_procedure('file-png-load')
    cfg = load_proc.create_config()
    cfg.set_property('run-mode', Gimp.RunMode.NONINTERACTIVE)
    cfg.set_property('file', Gio.File.new_for_path(temp_scaled_file))
    result = load_proc.run(cfg)
    if result.index(0) != Gimp.PDBStatusType.SUCCESS:
        raise RuntimeError('GIMP could not load the processed image.')
    new_image = result.index(1)

    # ADD LAYER WITH NEW IMAGE
    Gimp.progress_set_text("Creating layer")
    Gimp.context_set_interpolation(3)
    if "scale" in model.lower():
        image.scale(new_image.get_width(), new_image.get_height())
    else:
        new_image.scale(image.get_width(), image.get_height())
    layerName = info[model]['MenuLabel']
    if config.find_property('model') is not None:
        layerName += f"-{config.get_property('model')}"
    elif config.find_property('checkpoint') is not None:
        layerName += f"-{config.get_property('checkpoint')}"
    new_layer = Gimp.Layer.new_from_visible(new_image, image, layerName)
    image.insert_layer(new_layer, None, -1)
    
    # DELETE TEMPORARY FILES
    new_image.delete()
    Gimp.progress_update(1.0)

    return procedure.new_return_values(Gimp.PDBStatusType.SUCCESS, GLib.Error())

class AIProcess(Gimp.PlugIn):
    def do_set_i18n(self, procname):
        return True, 'gimp30-python', None

    def do_query_procedures(self):
        return [ k for k in info ]

    def do_create_procedure(self, name):
        procedure = Gimp.ImageProcedure.new(self, name, Gimp.PDBProcType.PLUGIN, partial( commonProcess, name ), None)

        if name == 'python-fu-AIScale-Steppe':
            add_choice(procedure, 'checkpoint', 'Model',
                       [(key, model[0]) for key, model in STEPPE_MODELS.items()], 'wan-200m')
            add_choice(procedure, 'tile-size', 'Tile size',
                       [('auto', 'Auto'), ('32', '32'), ('64', '64'), ('128', '128')], 'auto')
        elif name == 'python-fu-AIScale-Kandinsky':
            add_choice(procedure, 'kandinsky-scale', 'Scale',
                       [('1', 'x1'), ('2', 'x2'), ('4', 'x4')], '4')
            procedure.add_int_argument('creativity', 'Creativity', 'Detail synthesis strength',
                                       0, 8, 4, GObject.ParamFlags.READWRITE)
        elif 'RealSR' in name:
            model_choice = Gimp.Choice.new()
            model_choice.add("DF2K_JPEG", 0, "DF2K_JPEG", "")
            model_choice.add("DF2K", 1, "DF2K", "")
            procedure.add_choice_argument ("model", "Model", "Model", model_choice, "DF2K_JPEG", GObject.ParamFlags.READWRITE)
        elif 'Waifu2x' in name:
            model_choice = Gimp.Choice.new()
            model_choice.add("cunet", 0, "cunet", "")
            model_choice.add("upconv_7_anime_style_art_rgb", 1, "upconv_7_anime_style_art_rgb", "")
            model_choice.add("upconv_7_photo", 2, "upconv_7_photo", "")
            procedure.add_choice_argument ("model", "Model", "Model", model_choice, "cunet", GObject.ParamFlags.READWRITE)
            procedure.add_int_argument("noise", "Noise", "Noise", 0, 4, 0, GObject.ParamFlags.READWRITE)
        elif 'CUGAN' in name:
            model_choice = Gimp.Choice.new()
            model_choice.add("se", 0, "se", "")
            model_choice.add("pro", 1, "pro", "")
            model_choice.add("nose", 2, "nose", "")
            procedure.add_choice_argument ("model", "Model", "Model", model_choice, "se", GObject.ParamFlags.READWRITE)
            procedure.add_int_argument("noise", "Noise", "Noise", 0, 4, 0, GObject.ParamFlags.READWRITE)
            if "scale" in name.lower():
                procedure.add_int_argument("scale", "Scale", "Scale", 0, 2, 0, GObject.ParamFlags.READWRITE)
        elif 'ESRGAN' in name:
            model_choice = Gimp.Choice.new()
            model_choice.add("realesr-animevideov3", 0, "realesr-animevideov3", "")
            model_choice.add("realesrgan-x4plus", 1, "realesrgan-x4plus", "")
            model_choice.add("realesrgan-x4plus-anime", 2, "realesrgan-x4plus-anime", "")
            model_choice.add("AnimeSharp-4x", 3, "AnimeSharp-4x", "")
            model_choice.add("RealESRGAN_General_x4_v3", 4, "RealESRGAN_General_x4_v3", "")
            model_choice.add("UltraSharp-4x", 5, "UltraSharp-4x", "")
            procedure.add_choice_argument ("model", "Model", "Model", model_choice, "realesr-animevideov3", GObject.ParamFlags.READWRITE)
            if "scale" in name.lower():
                procedure.add_int_argument("scale", "Scale", "Scale", 0, 2, 0, GObject.ParamFlags.READWRITE)
        elif 'SRMD' in name:
            procedure.add_int_argument("noise", "Noise", "Noise", 0, 11, 0, GObject.ParamFlags.READWRITE)
            if "scale" in name.lower():
                procedure.add_int_argument("scale", "Scale", "Scale", 0, 2, 0, GObject.ParamFlags.READWRITE)
                               
        #COMMON
        procedure.set_menu_label(info[name]["MenuLabel"])
        if "scale" in name.lower():
            procedure.add_menu_path("<Image>/Filters/Cedrick/AI Scale/")
        else:
            procedure.add_menu_path("<Image>/Filters/Cedrick/AI Denoise/")
        procedure.set_image_types("*")
        procedure.set_documentation("Change the size of the image content with AI algorithms", globals()["__doc__"], name)
        procedure.set_attribution("Cedrick Collomb", "MIT License", "2025")
        
        return procedure
        
Gimp.main(AIProcess.__gtype__, sys.argv)
