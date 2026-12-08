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

BEN3_PROCEDURE = 'python-fu-AIMask-BEN3'
BIREFNET_PROCEDURE = 'python-fu-AIMask-BiRefNet'
MASK_PROCEDURES = (BEN3_PROCEDURE, BIREFNET_PROCEDURE)
VITMATTE_WEIGHTS = 'ViTMatte-small-composition-1k.safetensors'
WAIFU2X_DENOISE = 'python-fu-AIDenoise-Waifu2x'
DACLIP_PROCEDURE = 'python-fu-AIRestore-DAClip'
DACLIP_WEIGHTS = 'models/daclip-uir.safetensors'
XRESTORMER_UPSCALE = 'python-fu-AIScale-XRestormer'
XRESTORMER_TASKS = {
    XRESTORMER_UPSCALE: ('Upscale', 'sr-x4'),
    'python-fu-AIDenoise-XRestormer': ('Denoise', 'denoise'),
    'python-fu-AIDerain-XRestormer': ('Derain', 'derain'),
    'python-fu-AIDehaze-XRestormer': ('Dehaze', 'dehaze'),
    'python-fu-AIDeblur-XRestormer': ('Deblur', 'deblur'),
}
NAFNET_MODELS = {
    'python-fu-AIDerain-NAFNet': ('Derain', {
        'derain': 'ClearView Mid',
        'derain-small': 'ClearView Small',
        'derain-large': 'ClearView Large',
    }),
    'python-fu-AIDenoise-NAFNet': ('Denoise', {
        'sidd-width32': 'SIDD width 32',
        'sidd-width64': 'SIDD width 64',
    }),
    'python-fu-AIDeblur-NAFNet': ('Deblur', {
        'gopro-width32': 'GoPro width 32',
        'gopro-width64': 'GoPro width 64',
        'reds-width64': 'REDS width 64',
    }),
}
BIREFNET_MODELS = {
    'lite': ('BiRefNet_lite', 1024, None),
    'general': ('BiRefNet', 1024, None),
    'matting': ('BiRefNet-matting', 1024, None),
    'dynamic': ('BiRefNet_dynamic', 1024, None),
    'hr': ('BiRefNet_HR', 2048, None),
    'hr-matting': ('BiRefNet_HR-matting', 2048, None),
    'lite-2k': ('BiRefNet_lite-2K', 2560, 1440),
}

info = {'python-fu-AIScale-RealSR': {'MenuLabel': 'RealSR', 'dir': "realsr-ncnn-vulkan-20220728-windows", 'exe': "realsr-ncnn-vulkan.exe"},
        'python-fu-AIScale-Waifu2x': {'MenuLabel': 'Waifu2x', 'dir': "waifu2x-ncnn-vulkan-20250504-windows", 'exe': "waifu2x-ncnn-vulkan.exe"},
        'python-fu-AIScale-RealCUGAN': {'MenuLabel': 'RealCUGAN', 'dir': "realcugan-ncnn-vulkan-20220728-windows", 'exe': "realcugan-ncnn-vulkan.exe"},
        'python-fu-AIScale-RealESRGAN': {'MenuLabel': 'RealESRGAN', 'dir': "realesrgan-ncnn-vulkan-v0.2.0-windows", 'exe': "realesrgan-ncnn-vulkan.exe"},
        'python-fu-AIScale-SRMD': {'MenuLabel': 'SRMD', 'dir': "srmd-ncnn-vulkan-20220728-windows", 'exe': "srmd-ncnn-vulkan.exe" },
        'python-fu-AIScale-Steppe': {'MenuLabel': 'Steppe x2', 'dir': 'Steppe', 'exe': 'sd-cli.exe'},
        'python-fu-AIScale-Kandinsky': {'MenuLabel': 'Kandinsky ImageSR 2.0', 'dir': 'Kandinsky', 'exe': 'sd-cli.exe'},
        BEN3_PROCEDURE: {'MenuLabel': 'BEN3', 'dir': 'BEN3', 'exe': 'sd-cli.exe'},
        BIREFNET_PROCEDURE: {'MenuLabel': 'BiRefNet', 'dir': 'BEN3', 'exe': 'sd-cli.exe'},
        'python-fu-AIDenoise-RealSR': {'MenuLabel': 'RealSR', 'dir': "realsr-ncnn-vulkan-20220728-windows", 'exe': "realsr-ncnn-vulkan.exe"},
        WAIFU2X_DENOISE: {'MenuLabel': 'Waifu2x', 'dir': "waifu2x-ncnn-vulkan-20250504-windows", 'exe': "waifu2x-ncnn-vulkan.exe"},
        'python-fu-AIDenoise-RealCUGAN': {'MenuLabel': 'RealCUGAN', 'dir': "realcugan-ncnn-vulkan-20220728-windows", 'exe': "realcugan-ncnn-vulkan.exe"},
        'python-fu-AIDenoise-RealESRGAN': {'MenuLabel': 'RealESRGAN', 'dir': "realesrgan-ncnn-vulkan-v0.2.0-windows", 'exe': "realesrgan-ncnn-vulkan.exe"},
        'python-fu-AIDenoise-SRMD': {'MenuLabel': 'SRMD', 'dir': "srmd-ncnn-vulkan-20220728-windows", 'exe': "srmd-ncnn-vulkan.exe" }  }

STEPPE_MODELS = {
    'wan-200m': ('Wan 200M', 'steppe_wan_2_1_200M_1step', 'wan_2.1_vae'),
    'wan-20m': ('Wan 20M lite', 'steppe_wan_2_1_20M_1step', 'wan_2.1_vae'),
    'flux2-200m': ('Flux.2 200M', 'steppe_flux_2_200M_1step', 'flux2-vae'),
    'flux2-20m': ('Flux.2 20M lite', 'steppe_flux_2_20M_1step', 'flux2-vae'),
}
info.update({
    name: {'MenuLabel': 'X-Restormer', 'dir': 'XRestormer', 'exe': 'sd-cli.exe'}
    for name in XRESTORMER_TASKS
})

info.update({
    name: {'MenuLabel': 'NAFNet', 'dir': 'XRestormer', 'exe': 'sd-cli.exe'}
    for name in NAFNET_MODELS
})

info[DACLIP_PROCEDURE] = {'MenuLabel': 'DA-CLIP', 'dir': 'XRestormer', 'exe': 'sd-cli.exe'}

NCNN_MODELS = {
    'RealSR': ('DF2K_JPEG', 'DF2K'),
    'Waifu2x': ('cunet', 'upconv_7_anime_style_art_rgb', 'upconv_7_photo'),
    'RealCUGAN': ('se', 'pro', 'nose'),
    'RealESRGAN': ('realesr-animevideov3', 'realesrgan-x4plus', 'realesrgan-x4plus-anime',
                  'AnimeSharp-4x', 'RealESRGAN_General_x4_v3', 'UltraSharp-4x'),
}
UPSCALE_SCALES = {
    'RealSR': (4,),
    'Waifu2x': (2, 4, 8, 16, 32),
    'RealCUGAN': (2, 3, 4),
    'RealESRGAN': (2, 3, 4),
    'SRMD': (2, 3, 4),
    'Steppe': (2,),
    'Kandinsky': (1, 2, 4),
    'XRestormer': (4,),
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


def diffusion_weights(backend, checkpoint=None):
    if backend == 'Steppe':
        _, weights, vae = STEPPE_MODELS[checkpoint]
        return (f'models/steppe/{weights}.safetensors', f'models/vae/{vae}.safetensors')
    return ('models/kandinsky_image_sr/transformer-Q8_0.gguf',
            'models/kandinsky_image_sr/vae.safetensors')


def diffusion_arguments(model, directory, config):
    backend = model.rsplit('-', 1)[-1]
    if backend == 'Steppe':
        files = diffusion_weights(backend, config.get_property('checkpoint'))
        tile = config.get_property('tile-size')
        options = ['--steppe-hff', str(config.get_property('sharpness-target'))]
        if tile != 'auto':
            options.extend(['--upscale-tile-size', tile])
    else:
        files = diffusion_weights(backend)
        options = ['--kandinsky-scale', config.get_property('kandinsky-scale'),
                   '--kandinsky-creativity', str(config.get_property('creativity'))]
    weights, vae = [os.path.join(directory, path) for path in files]
    return ['-M', 'upscale', '--upscale-model', weights, '--vae', vae, *options], [weights, vae]


def xrestormer_weights(task):
    return f'models/xrestormer-{task}.safetensors'


def nafnet_weights(directory, key):
    return os.path.join(directory, 'models', f'nafnet-{key}.safetensors')


def installed_models(backend, directory, scale):
    if backend == 'Steppe':
        candidates = [(key, values[0], diffusion_weights(backend, key))
                      for key, values in STEPPE_MODELS.items()]
    elif backend == 'Kandinsky':
        candidates = [('q8', 'Q8_0', diffusion_weights(backend))]
    elif backend == 'XRestormer':
        candidates = [('sr-x4', 'X-Restormer', (xrestormer_weights('sr-x4'),))]
    else:
        models = NCNN_MODELS.get(backend, ('SRMD',))
        if backend == 'RealESRGAN':
            # Only AnimeVideo has native x2/x3 weights.
            if scale != 4:
                models = models[:1]
            paths = [f'models/{key}-x{scale}' if key == models[0] else f'models/{key}'
                     for key in models]
        elif backend == 'RealCUGAN':
            paths = [f'models-{key}/up{scale}x-no-denoise' for key in models]
        elif backend == 'RealSR':
            paths = [f'models-{key}/x4' for key in models]
        elif backend == 'Waifu2x':
            # Waifu2x uses its x2 weights for each pass at larger power-of-two scales.
            paths = [f'models-{key}/scale2.0x_model' for key in models]
        else:
            paths = [f'models-srmd/srmdnf_x{scale}']
        candidates = [(key, key, (path + '.param', path + '.bin'))
                      for key, path in zip(models, paths)]
    return [(key, label) for key, label, files in candidates
            if all(os.path.isfile(os.path.join(directory, file)) for file in files)]


def fill_upscale_dialog(dialog, config, backend, directory):
    available = {scale: installed_models(backend, directory, scale) for scale in UPSCALE_SCALES[backend]}
    scales = [scale for scale, models in available.items() if models] or list(available)
    scale_property = {'Kandinsky': 'kandinsky-scale', 'Waifu2x': 'waifu-scale'}.get(backend, 'scale')
    model_property = 'checkpoint' if backend == 'Steppe' else 'model'

    has_scale = config.find_property(scale_property) is not None
    has_model = config.find_property(model_property) is not None

    grid = Gtk.Grid(column_spacing=12, row_spacing=6, margin_start=12, margin_end=12, margin_bottom=6)
    scale_combo = Gtk.ComboBoxText(hexpand=True)
    model_combo = Gtk.ComboBoxText(hexpand=True)
    for row, (label, combo) in enumerate((('Scale', scale_combo), ('Model', model_combo))):
        caption = Gtk.Label.new_with_mnemonic('_' + label)
        caption.set_xalign(0)
        caption.set_mnemonic_widget(combo)
        grid.attach(caption, 0, row, 1, 1)
        grid.attach(combo, 1, row, 1, 1)
    for scale in scales:
        scale_combo.append(str(scale), f'x{scale}')

    def select_models(combo):
        models = available[int(combo.get_active_id())]
        selected = config.get_property(model_property) if has_model else None
        model_combo.remove_all()
        for key, label in models:
            model_combo.append(key, label)
        if models:
            if not selected or not model_combo.set_active_id(selected):
                model_combo.set_active(0)
        else:
            model_combo.append('', 'No installed model')
            model_combo.set_active(0)
        model_combo.set_sensitive(bool(models))
        dialog.set_response_sensitive(Gtk.ResponseType.OK, bool(models))

    def sync_scale(*_):
        scale = scales[0]
        if has_scale:
            value = config.get_property(scale_property)
            scale = value + 2 if scale_property == 'scale' else int(value)
        scale_combo.set_active_id(str(scale if scale in scales else scales[0]))

    def change_scale(combo):
        if has_scale:
            value = combo.get_active_id()
            config.set_property(scale_property, int(value) - 2 if scale_property == 'scale' else value)
        select_models(combo)

    def change_model(combo):
        value = combo.get_active_id()
        if has_model and value and value != config.get_property(model_property):
            config.set_property(model_property, value)

    scale_combo.connect('changed', change_scale)
    sync_scale()
    model_combo.connect('changed', change_model)
    config_handlers = []
    if has_scale:
        config_handlers.append(config.connect(f'notify::{scale_property}', sync_scale))
    if has_model:
        config_handlers.append(config.connect(
            f'notify::{model_property}', lambda *_: model_combo.set_active_id(config.get_property(model_property))))
    def disconnect_config(*_):
        for handler in config_handlers:
            config.disconnect(handler)

    dialog.connect('destroy', disconnect_config)

    content = dialog.get_content_area()
    content.pack_start(grid, False, False, 0)
    content.reorder_child(grid, 0)
    grid.show_all()
    return scale_combo, model_combo, scale_property, model_property


def birefnet_weights(directory, key):
    name, _, _ = BIREFNET_MODELS[key]
    return os.path.join(directory, 'models', 'matting', name + '.safetensors')


def fill_checkpoint_dropdown(dialog, config, installed):
    combo = Gtk.ComboBoxText(hexpand=True)
    for key, label in installed:
        combo.append(key, label)
    if not combo.set_active_id(config.get_property('checkpoint')):
        combo.set_active(0)

    label = Gtk.Label.new_with_mnemonic('_Model')
    label.set_mnemonic_widget(combo)
    row = Gtk.Box(spacing=12, margin_start=12, margin_end=12)
    row.pack_start(label, False, False, 0)
    row.pack_start(combo, True, True, 0)
    content = dialog.get_content_area()
    content.pack_start(row, False, False, 0)
    content.reorder_child(row, 0)
    row.show_all()
    return combo


def commonProcess(model, procedure, run_mode, image, layers, config, data):
    directory = os.path.join(os.path.dirname(os.path.realpath(__file__)), info[model]['dir'])
    upscale = model.startswith('python-fu-AIScale-')
    installed = []
    if model == BIREFNET_PROCEDURE:
        installed = [(key, values[0]) for key, values in BIREFNET_MODELS.items()
                     if os.path.isfile(birefnet_weights(directory, key))]
    elif model in NAFNET_MODELS:
        installed = [(key, label) for key, label in NAFNET_MODELS[model][1].items()
                     if os.path.isfile(nafnet_weights(directory, key))]
    show_dialog = bool(installed) if model == BIREFNET_PROCEDURE or model in NAFNET_MODELS else True
    if model in XRESTORMER_TASKS:
        _, task = XRESTORMER_TASKS[model]
        show_dialog = os.path.isfile(os.path.join(directory, xrestormer_weights(task)))
    if run_mode == Gimp.RunMode.INTERACTIVE and show_dialog and model != DACLIP_PROCEDURE:
        GimpUi.init(model)
        dialog = GimpUi.ProcedureDialog.new(procedure, config)
        if not upscale and config.find_property('model') is not None:
            radio_frame = dialog.get_widget("model", GimpUi.IntRadioFrame)
            radio_frame.get_children()[0].set_orientation(Gtk.Orientation.HORIZONTAL)
        if config.find_property('noise') is not None:
            values = range(11) if 'SRMD' in model else range(4)
            store_noise = GimpUi.IntStore.new(['Off', *map(str, values)])
            widget_noise = dialog.get_int_radio('noise', store_noise)
            widget_noise.get_children()[0].set_orientation(Gtk.Orientation.HORIZONTAL)
            widget_noise.show()
        if upscale:
            extra_options = [key for key in ('noise', 'tile-size', 'sr-tile-size', 'sharpness-target', 'creativity')
                             if config.find_property(key)]
            if extra_options:
                dialog.fill(extra_options)
            scale_combo, model_combo, scale_property, model_property = fill_upscale_dialog(
                dialog, config, model.rsplit('-', 1)[-1], directory)
        elif model in MASK_PROCEDURES:
            dialog.get_spin_scale('trimap-radius', 1.0)
            dialog.set_sensitive('trimap-radius', True, config, 'use-refiner', False)
            dialog.fill(['use-refiner', 'trimap-radius'])
            if model == BIREFNET_PROCEDURE:
                checkpoint_combo = fill_checkpoint_dropdown(dialog, config, installed)
        elif model in NAFNET_MODELS:
            dialog.fill(['tile-size'])
            checkpoint_combo = fill_checkpoint_dropdown(dialog, config, installed)
        else:
            dialog.fill(None)
        dialog.set_position(Gtk.WindowPosition.CENTER)
        if not dialog.run():
            dialog.destroy()
            return procedure.new_return_values(Gimp.PDBStatusType.CANCEL, GLib.Error())
        if upscale:
            if config.find_property(scale_property) is not None:
                value = scale_combo.get_active_id()
                config.set_property(scale_property, int(value) - 2 if scale_property == 'scale' else value)
            if config.find_property(model_property) is not None:
                config.set_property(model_property, model_combo.get_active_id())
        elif model == BIREFNET_PROCEDURE or model in NAFNET_MODELS:
            config.set_property('checkpoint', checkpoint_combo.get_active_id())
        dialog.destroy()

    executable = os.path.join(directory, info[model]['exe'])
    arguments = [executable]
    if info[model]['exe'] == 'sd-cli.exe':
        if model == BEN3_PROCEDURE:
            weights = [os.path.join(directory, 'models', 'matting', 'ben3.pth')]
            options = ['-M', 'remove_bg', '-m', weights[0]]
        elif model == BIREFNET_PROCEDURE:
            key = config.get_property('checkpoint')
            _, width, height = BIREFNET_MODELS[key]
            weights = [birefnet_weights(directory, key)]
            options = ['-M', 'remove_bg', '-m', weights[0], '--matting-size', str(width)]
            if height is not None:
                options.extend(['--matting-height', str(height)])
        elif model in XRESTORMER_TASKS:
            _, task = XRESTORMER_TASKS[model]
            weights = [os.path.join(directory, xrestormer_weights(task))]
            tile_property = 'sr-tile-size' if model == XRESTORMER_UPSCALE else 'tile-size'
            options = ['-M', 'upscale', '--upscale-model', weights[0],
                       '--upscale-tile-size', config.get_property(tile_property)]
        elif model in NAFNET_MODELS:
            weights = [nafnet_weights(directory, config.get_property('checkpoint'))]
            options = ['-M', 'upscale', '--upscale-model', weights[0],
                       '--upscale-tile-size', config.get_property('tile-size')]
        elif model == DACLIP_PROCEDURE:
            weights = [os.path.join(directory, DACLIP_WEIGHTS)]
            options = ['-M', 'upscale', '--upscale-model', weights[0]]
        else:
            options, weights = diffusion_arguments(model, directory, config)
        use_refiner = model in MASK_PROCEDURES and config.get_property('use-refiner')
        if use_refiner:
            refiner = os.path.join(directory, 'models', 'matting', VITMATTE_WEIGHTS)
            weights.append(refiner)
            options.extend(['--matting-refiner', refiner, '--trimap-radius',
                            str(config.get_property('trimap-radius'))])
        missing = [path for path in [executable, *weights] if not os.path.isfile(path)]
        if missing:
            error = GLib.Error()
            installer = 'install-upscalers.ps1'
            if model == BEN3_PROCEDURE:
                installer += ' -BEN3'
            elif model == BIREFNET_PROCEDURE:
                installer += f" -BiRefNet {config.get_property('checkpoint')}"
            elif model in XRESTORMER_TASKS:
                installer += ' -XRestormer'
            elif model in NAFNET_MODELS:
                installer += ' -NAFNet'
            elif model == DACLIP_PROCEDURE:
                installer += ' -DAClip'
            if use_refiner:
                installer += ' -ViTMatte'
            error.message = f"Run {installer} from the AIProcess folder to install:\n" + "\n".join(missing)
            if model in XRESTORMER_TASKS or model in NAFNET_MODELS or model == DACLIP_PROCEDURE:
                error.message += f"\nSee the AIProcess README for downloading and converting {info[model]['MenuLabel']} weights."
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
    masking = model in MASK_PROCEDURES
    operation = 'Masking foreground' if masking else 'Processing image'
    Gimp.progress_init(f"{info[model]['MenuLabel']}: {operation}")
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
    if config.find_property('waifu-scale') is not None:
        arguments.extend(['-s', config.get_property('waifu-scale')])
    if model == WAIFU2X_DENOISE:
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
                    if masking and label != 'Loading model weights':
                        label = operation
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

    if masking:
        try:
            add_foreground_mask(image, new_image, info[model]['MenuLabel'])
        finally:
            new_image.delete()
        Gimp.progress_update(1.0)
        return procedure.new_return_values(Gimp.PDBStatusType.SUCCESS, GLib.Error())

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
    elif model in XRESTORMER_TASKS:
        layerName += f" {XRESTORMER_TASKS[model][0]}"
    new_layer = Gimp.Layer.new_from_visible(new_image, image, layerName)
    image.insert_layer(new_layer, None, -1)
    
    # DELETE TEMPORARY FILES
    new_image.delete()
    Gimp.progress_update(1.0)

    return procedure.new_return_values(Gimp.PDBStatusType.SUCCESS, GLib.Error())

def add_foreground_mask(image, cutout, model_label):
    if (cutout.get_width(), cutout.get_height()) != (image.get_width(), image.get_height()):
        raise RuntimeError(f'{model_label} returned a cutout with unexpected dimensions.')
    source = cutout.get_layers()[0]
    if not source.has_alpha():
        raise RuntimeError(f'{model_label} returned a cutout without an alpha channel.')

    layer = Gimp.Layer.new_from_drawable(source, image)
    layer.set_name(f'{model_label} Foreground')
    image.undo_group_start()
    try:
        if not image.insert_layer(layer, None, 0):
            raise RuntimeError(f'GIMP could not insert the {model_label} foreground layer.')
        mask = layer.create_mask(Gimp.AddMaskType.ALPHA_TRANSFER)
        if mask is None or not layer.add_mask(mask):
            image.remove_layer(layer)
            raise RuntimeError(f'GIMP could not attach the {model_label} layer mask.')
    finally:
        image.undo_group_end()


class AIProcess(Gimp.PlugIn):
    def do_set_i18n(self, procname):
        return True, 'gimp30-python', None

    def do_query_procedures(self):
        return [ k for k in info ]

    def do_create_procedure(self, name):
        procedure = Gimp.ImageProcedure.new(self, name, Gimp.PDBProcType.PLUGIN, partial( commonProcess, name ), None)

        if name in XRESTORMER_TASKS:
            sizes = ('512', '768', '1024', '2048', '4096')
            if name == XRESTORMER_UPSCALE:
                add_choice(procedure, 'sr-tile-size', 'Tile size',
                           [(size, size) for size in ('128', '256', '384', *sizes)], '128')
            else:
                add_choice(procedure, 'tile-size', 'Tile size', [(size, size) for size in sizes], '512')
        elif name in NAFNET_MODELS:
            models = NAFNET_MODELS[name][1]
            add_choice(procedure, 'checkpoint', 'Model', models.items(), next(iter(models)))
            add_choice(procedure, 'tile-size', 'Tile size',
                       [(size, size) for size in ('512', '768', '1024', '2048', '4096')], '512')
        elif name == BIREFNET_PROCEDURE:
            add_choice(procedure, 'checkpoint', 'Model',
                       [(key, values[0]) for key, values in BIREFNET_MODELS.items()], 'lite')
        elif name == 'python-fu-AIScale-Steppe':
            add_choice(procedure, 'checkpoint', 'Model',
                       [(key, model[0]) for key, model in STEPPE_MODELS.items()], 'wan-200m')
            add_choice(procedure, 'tile-size', 'Tile size',
                       [('auto', 'Auto'), ('32', '32'), ('64', '64'), ('128', '128')], 'auto')
            procedure.add_double_argument('sharpness-target', 'Sharpness target',
                                          'Use 0 to 1, or a negative value to let Steppe choose.',
                                          -1.0, 1.0, 0.9, GObject.ParamFlags.READWRITE)
        elif name == 'python-fu-AIScale-Kandinsky':
            add_choice(procedure, 'kandinsky-scale', 'Scale',
                       [('1', 'x1'), ('2', 'x2'), ('4', 'x4')], '4')
            procedure.add_int_argument('creativity', 'Creativity', 'Detail synthesis strength',
                                       0, 8, 4, GObject.ParamFlags.READWRITE)
        else:
            backend = name.rsplit('-', 1)[-1]
            models = ('cunet',) if name == WAIFU2X_DENOISE else NCNN_MODELS.get(backend)
            if models:
                add_choice(procedure, 'model', 'Model', [(key, key) for key in models], models[0])
            if backend in ('Waifu2x', 'RealCUGAN', 'SRMD'):
                maximum = 11 if backend == 'SRMD' else 4
                procedure.add_int_argument('noise', 'Noise', 'Noise', 0, maximum, 0, GObject.ParamFlags.READWRITE)
            if name.startswith('python-fu-AIScale-'):
                if backend in ('RealCUGAN', 'RealESRGAN', 'SRMD'):
                    procedure.add_int_argument('scale', 'Scale', 'Scale', 0, 2, 0, GObject.ParamFlags.READWRITE)
                elif backend == 'Waifu2x':
                    add_choice(procedure, 'waifu-scale', 'Scale',
                               [(str(scale), f'x{scale}') for scale in UPSCALE_SCALES[backend]], '2')

        if name in MASK_PROCEDURES:
            procedure.add_boolean_argument('use-refiner', 'Enable ViTMatte refiner',
                                           'Refine the edges of the foreground mask using ViTMatte.',
                                           True, GObject.ParamFlags.READWRITE)
            procedure.add_int_argument('trimap-radius', 'Trimap radius',
                                       'Width of the refinement band in original image pixels (0–256).',
                                       0, 256, 8, GObject.ParamFlags.READWRITE)

        #COMMON
        procedure.set_menu_label(info[name]["MenuLabel"])
        if name in XRESTORMER_TASKS:
            submenu, _ = XRESTORMER_TASKS[name]
            procedure.add_menu_path(f"<Image>/Filters/AI Filters/{submenu}/")
        elif name in NAFNET_MODELS:
            submenu, _ = NAFNET_MODELS[name]
            procedure.add_menu_path(f"<Image>/Filters/AI Filters/{submenu}/")
        elif name == DACLIP_PROCEDURE:
            for submenu in ('Denoise', 'Deblur', 'Derain', 'Dehaze'):
                procedure.add_menu_path(f"<Image>/Filters/AI Filters/{submenu}/")
        elif name in MASK_PROCEDURES:
            procedure.add_menu_path("<Image>/Filters/AI Filters/Remove Background/")
        elif "scale" in name.lower():
            procedure.add_menu_path("<Image>/Filters/AI Filters/Upscale/")
        elif name == WAIFU2X_DENOISE:
            procedure.add_menu_path("<Image>/Filters/AI Filters/Denoise/")
        # Keep the older upscale-then-downscale procedures available to PDB callers.
        procedure.set_image_types("*")
        description = (f"Create an editable foreground layer mask with {info[name]['MenuLabel']}" if name in MASK_PROCEDURES
                       else "Change the size of the image content with AI algorithms")
        if name in XRESTORMER_TASKS:
            description = f"{XRESTORMER_TASKS[name][0]} an image using X-Restormer"
        elif name in NAFNET_MODELS:
            description = f"{NAFNET_MODELS[name][0]} an image using NAFNet"
        elif name == DACLIP_PROCEDURE:
            description = "Automatically detect and restore image degradation using DA-CLIP"
        procedure.set_documentation(description, globals()["__doc__"], name)
        procedure.set_attribution("Cedrick Collomb", "MIT License", "2025")
        
        return procedure
        
Gimp.main(AIProcess.__gtype__, sys.argv)
