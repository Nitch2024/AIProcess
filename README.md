# AIProcess
Gimp 3.0 python plugin to run external local AI processing tools and filters

# Supported tools

- [Real-CUGAN by Nihui](https://github.com/nihui/realcugan-ncnn-vulkan)
- [RealSR by Nihui](https://github.com/nihui/realsr-ncnn-vulkan)
- [Waifu2x by Nihui](https://github.com/nihui/waifu2x-ncnn-vulkan)
- [Real-ESRGAN by Xinntao](https://github.com/xinntao/Real-ESRGAN-ncnn-vulkan)
- [Additional Real-ESRGAN weights by Nenotriple](https://github.com/Nenotriple/gimp_upscale)
- [SRMD by Nihui](https://github.com/nihui/srmd-ncnn-vulkan)
- [Steppe by TensorForger](https://github.com/TensorForger/ComfyUI-Steppe) for 2× upscaling with Wan 2.1 or Flux.2.
- [Kandinsky ImageSR 2.0](https://huggingface.co/kandinskylab/Kandinsky-ImageSR-2.0) for 1× restoration and 2× or 4× upscaling with adjustable creativity.
- [BEN3 by Prama LLC](https://github.com/PramaLLC/BEN3) for foreground masking, powered by [stable-diffusion.cpp-ben3](https://github.com/Nitch2024/stable-diffusion.cpp-ben3).
- [BiRefNet](https://github.com/ZhengPeng7/BiRefNet) for background removal with seven selectable checkpoints, powered by [stable-diffusion.cpp-ben3](https://github.com/Nitch2024/stable-diffusion.cpp-ben3).

- [X-Restormer](https://github.com/Andrew0613/X-Restormer) for 4× upscaling, denoising, deraining, dehazing, and deblurring. [Windows Vulkan runtime](https://github.com/Nitch2024/stable-diffusion.cpp-ir)
- [NAFNet](https://github.com/megvii-research/NAFNet) for camera noise, motion blur, and deraining, with SIDD, GoPro, REDS, and ClearView checkpoints.
- [DA-CLIP](https://github.com/Algolzw/daclip-uir) for automatic restoration of multiple kinds of image degradation.

# Install
1. Create a folder called AIProcess placed inside the Gimp plugins folder (%appdata%\GIMP\3.0\plug-ins)
2. Copy all the files and folders into the AIProcess folder
3. For Steppe and Kandinsky, open PowerShell in that folder and run:

   ```powershell
   powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\install-upscalers.ps1
   ```

   The installer puts the Windows x64 Vulkan runtimes and weights beside `AIProcess.py`. The default download is about 6 GB and includes Wan, Flux.2, and Kandinsky Q8_0. Run the same command again to resume interrupted downloads. Complete files are skipped. You need a Vulkan-capable GPU with current drivers.

   To install just one upscaler, run these commands from the same PowerShell window:

   ```powershell
   .\install-upscalers.ps1 -Upscaler Steppe -SteppeModels wan
   .\install-upscalers.ps1 -Upscaler Kandinsky
   ```

   If your PowerShell policy blocks direct invocation, pass the options after the script path in the first command. Select an installed Steppe model in its filter dialog. Steppe defaults to Wan 200M. Kandinsky uses Q8_0.

4. To install BEN3 on its own (about 500 MB), run:

   ```powershell
   powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\install-upscalers.ps1 -BEN3
   ```

5. For BiRefNet, install Lite first (about 210 MB including the runtime):

   ```powershell
   powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\install-upscalers.ps1 -BiRefNet lite
   ```

   Use `-BiRefNet all` for all seven checkpoints or specify a model such as `general`, `matting`, `dynamic`, `hr`, `hr-matting`, or `lite-2k`.

6. BEN3 and BiRefNet enable ViTMatte refinement by default. Install the refiner:

   ```powershell
   powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\install-upscalers.ps1 -ViTMatte
   ```

7. Run or restart GIMP

## Install image restoration models

Run the installer from the AIProcess plug-in folder.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\install-upscalers.ps1 -XRestormer
```

If you already have converted checkpoints, add `-XRestormerWeights "C:\path\to\converted-models"` to that command. Otherwise, open PowerShell in the new `XRestormer` folder. Download the authors' checkpoints, then convert the tasks you want to use. The runtime installer provides `convert_xrestormer.py`.

```powershell
py -m pip install gdown torch safetensors
py -m gdown --folder https://drive.google.com/drive/folders/16WxegSAN_sescgrfW4ZMO4b6TcR_7T24
py .\convert_xrestormer.py .\X-Restormer\Denoising\denoise_300k.pth .\models\xrestormer-denoise.safetensors
py .\convert_xrestormer.py .\X-Restormer\Deblurring\net_g_latest.pth .\models\xrestormer-deblur.safetensors
py .\convert_xrestormer.py .\X-Restormer\Deraining\net_g_155000.pth .\models\xrestormer-derain.safetensors
py .\convert_xrestormer.py .\X-Restormer\Dehazing\dehaze_300k.pth .\models\xrestormer-dehaze.safetensors
py .\convert_xrestormer.py .\X-Restormer\SR\net_g_latest.pth .\models\xrestormer-sr-x4.safetensors --scale 4
```

Restart GIMP and choose **X-Restormer** under **Filters → AI Filters → Upscale, Denoise, Derain, Dehaze, or Deblur**. Upscale produces a 4× result and defaults to 128-pixel input tiles to reduce GPU memory use. The other tasks preserve image dimensions. For dehazing, use a tile size that covers the image if your GPU has enough VRAM.

For NAFNet, install the same runtime using `-NAFNet`. If you have converted checkpoints, add `-NAFNetWeights "C:\path\to\converted-models"` to import them.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\install-upscalers.ps1 -NAFNet
```

The installer includes `XRestormer/README.txt` with the official checkpoint downloads and `convert_nafnet.py` to convert them. Save converted files under `XRestormer/models`. Choose **NAFNet** under **Filters → AI Filters → Denoise** for SIDD, **Deblur** for GoPro and REDS, or **Derain** for ClearView.

To install ClearView Small, Mid, and Large, open PowerShell in `XRestormer` and run the following after installing `torch` and `safetensors`. The converted checkpoints can also be imported with `-NAFNetWeights`.

```powershell
curl.exe -fL -o clearview-small.safetensors https://huggingface.co/dronefreak/clearview-derain-nafnet-small/resolve/main/model.safetensors
curl.exe -fL -o clearview-mid.safetensors https://huggingface.co/dronefreak/clearview-derain-nafnet/resolve/main/model.safetensors
curl.exe -fL -o clearview-large.safetensors https://huggingface.co/dronefreak/clearview-derain-nafnet-large/resolve/main/model.safetensors
py .\convert_nafnet.py .\clearview-small.safetensors .\models\nafnet-derain-small.safetensors
py .\convert_nafnet.py .\clearview-mid.safetensors .\models\nafnet-derain.safetensors
py .\convert_nafnet.py .\clearview-large.safetensors .\models\nafnet-derain-large.safetensors
```

For DA-CLIP, install the shared IR runtime with `-DAClip`. If you already have a converted checkpoint, pass the safetensors file with `-DAClipWeights` to import it.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\install-upscalers.ps1 -DAClip
```

Otherwise, open PowerShell in `XRestormer` and convert the two original checkpoints with the supplied converter.

```powershell
py -m pip install torch safetensors
curl.exe -fL -O https://huggingface.co/weblzw/daclip-uir-ViT-B-32-irsde/resolve/main/daclip_ViT-B-32.pt
curl.exe -fL -O https://huggingface.co/weblzw/daclip-uir-ViT-B-32-irsde/resolve/main/universal-ir.pth
py .\convert_daclip.py .\daclip_ViT-B-32.pt .\universal-ir.pth .\models\daclip-uir.safetensors --fp16
```

Choose **DA-CLIP** under **Filters → AI Filters → Denoise**, **Deblur**, **Derain**, or **Dehaze**. Every entry detects the degradation automatically and adds a restored layer at the original size. The 100-step restoration can take substantially longer than NAFNet or X-Restormer.

# Usage
1. Open an image
2. Go to **Filters → AI Filters → Upscale** and pick **Steppe x2**, **Kandinsky ImageSR 2.0**, or another upscaler. **Filters → AI Filters → Denoise** offers NAFNet, X-Restormer, DA-CLIP, and Waifu2x (CUnet at 1×).
3. Choose a scale, then choose one of the installed models for that scale. Set any remaining options and click OK.

For background masking, choose **Filters → AI Filters → Remove Background → BEN3** or **BiRefNet**. BiRefNet offers the installed checkpoints in a Model dropdown and uses the selected model’s inference resolution. Both filters process the visible composite and add a foreground layer with an editable mask. Hide the original layers to see the cutout on transparency.

**Enable ViTMatte refiner** is checked by default in both background removal dialogs. Uncheck it to use the coarse mask directly. **Trimap radius** defaults to 8 pixels and accepts any whole number from 0 to 256 (the runtime limit).
