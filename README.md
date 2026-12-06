# AIProcess
Gimp 3.0 python plugin to run external local AI processing tools and filters

# Current supported tools
[Real-CUGAN by Nihui](https://github.com/nihui/realcugan-ncnn-vulkan)  
[RealSR by Nihui](https://github.com/nihui/realsr-ncnn-vulkan)  
[Waifu2x by Nihui](https://github.com/nihui/waifu2x-ncnn-vulkan)  
[Real-ESRGAN by Xinntao](https://github.com/xinntao/Real-ESRGAN-ncnn-vulkan)  
[Additional Real-ESRGAN weights by Nenotriple](https://github.com/Nenotriple/gimp_upscale)  
[SRMD by Nihui](https://github.com/nihui/srmd-ncnn-vulkan)  

- [Steppe by TensorForger](https://github.com/TensorForger/ComfyUI-Steppe) for 2× upscaling with Wan 2.1 or Flux.2.
- [Kandinsky ImageSR 2.0](https://huggingface.co/kandinskylab/Kandinsky-ImageSR-2.0) for 1× restoration and 2× or 4× upscaling with adjustable creativity.

# Install
1. Create a folder called AIProcess placed inside the Gimp plugins folder (%appdata%\GIMP\3.0\plug-ins)
2. Copy all the files and folders into the AIProcess folder
3. For Steppe and Kandinsky, open PowerShell in that folder and run:

   ```powershell
   powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\install-upscalers.ps1
   ```

   The installer puts the Windows x64 Vulkan runtimes and weights beside `AIProcess.py`. The default download is about 6 GB and includes Wan, Flux.2, and Kandinsky Q8_0. Run the same command again to resume interrupted downloads. Complete files are skipped. You need a Vulkan-capable GPU with current drivers.

   To install just one upscaler or add Kandinsky's optional BF16 weights, run these commands from the same PowerShell window:

   ```powershell
   .\install-upscalers.ps1 -Upscaler Steppe -SteppeModels wan
   .\install-upscalers.ps1 -Upscaler Kandinsky
   .\install-upscalers.ps1 -Upscaler Kandinsky -KandinskyModel bf16
   ```

   If your PowerShell policy blocks direct invocation, pass the options after the script path in the first command. Select an installed model in the filter dialog. Steppe defaults to Wan 200M and Kandinsky defaults to Q8_0.

4. Run or restart GIMP

# Usage
1. Open an image
2. Go to **Filters → Cedrick → AI Scale** and pick **Steppe x2**, **Kandinsky ImageSR 2.0**, or another upscaler. Denoisers are under **AI Denoise**.
3. Change the options as desired and click Ok
