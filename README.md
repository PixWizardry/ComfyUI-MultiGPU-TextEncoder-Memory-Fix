# ComfyUI Multi-GPU Text Encoder Memory Fix

A community patch for repeated `Potential memory leak` warnings when ComfyUI moves a CLIP/text encoder to a secondary GPU. It clears a stale CPU tracking entry after the new GPU patcher takes ownership of the encoder. Normal leak detection stays enabled.

## Does this apply to my workflow?

The patch checks how ComfyUI loads the encoder. It has no model-name filter or GPU index check. GPU 1 is a common example. Other CUDA device indices can match the same conditions.

| Workflow | Coverage |
|---|---|
| MiniMax H3 Image with the encoder on GPU 1 | Hardware tested. The warning count fell from 14 to 0. |
| Other encoders using the same CPU-to-CUDA CLIP deep-clone path | Eligible by code. Hardware validation is still open. |
| Direct GPU loading, a custom loader that bypasses this path, or a clone without a temporary CPU registration | No matching entry to clean up. |
| CPU-only destinations, VAEs and diffusion model patchers without the CLIP flag | Outside the patch scope. |

**Build compatibility** is separate from model compatibility. The installer accepts only the verified version of `comfy/model_patcher.py` described below.

[Review the 16-line change](clip-deepclone.patch) · [View the upstream source](https://github.com/Comfy-Org/ComfyUI/blob/f9d2c1082613bce3cbf0c41a8285bc6a91a9f9a6/comfy/model_patcher.py#L509)

## Recognizing the warning

Look for this sequence after selecting a secondary GPU for CLIP. The encoder class and CUDA index will vary.

~~~text
Creating deepclone of <EncoderClass> for cuda:1.
Potential memory leak detected with model <EncoderClass>, doing a full garbage collect
WARNING, memory leak with model <EncoderClass>. Please make sure it is not being referenced from somewhere.
~~~

The deep-clone message alone is normal. Repeated warnings are a clue. The patch acts only when `deepclone_multigpu()` creates a distinct temporary CPU patcher marked `is_clip`, the CUDA destination takes its newly loaded module, and a tracking entry still points to that exact temporary patcher and module. Other causes of memory growth or warnings require separate investigation.

## Install

1. Stop ComfyUI. Save your work and back up any local edits.
2. Download and extract this repository outside ComfyUI. Keep `fix_clip.py` and `clip-deepclone.patch` together. Nothing goes in `custom_nodes`.
3. Open a terminal in the extracted folder. Replace the example path with the folder containing `main.py` and `comfy`. Use your ComfyUI Python interpreter. No additional packages are needed.

~~~powershell
python fix_clip.py check "C:\ComfyUI\"
python fix_clip.py install "C:\ComfyUI\"
~~~

The installer checks the SHA-256 of the target source and patched result, allowing LF or CRLF. It supports the file from **v0.50.0-10-gf9d2c1082**. It checks the file, not the entire repository. Other components may differ. If the source is unsupported, stop and compare your version with the diff. Never overwrite a newer file with an older copy to force installation.

The installer backs up the original as `comfy/model_patcher.py.multigpu-clip.bak` and changes only `comfy/model_patcher.py`. An already patched file is left alone. The installer does not add the separate CLIP device-selection change described in the report.

## Verify

Restart ComfyUI. Run your workflow with the text encoder assigned to the secondary GPU. Change the prompt and run it again to exercise encoding. Confirm that the image completes, the encoder uses the intended GPU, and the repeated warning is absent. 

Optional isolated regression test on a trusted checkout, before or after installation:

~~~powershell
python test_fix.py "C:\ComfyUI\"
~~~

Expect four PASS lines. The test executes selected methods from the local checkout using simulated patchers. It requires no GPU or model weights. It does not measure RAM or replace a real workflow test.

## Restore

Stop ComfyUI, then run the following from this folder and restart.

~~~powershell
python fix_clip.py restore "C:\ComfyUI\"
~~~

Restore requires the matching backup created by this installer and refuses unrelated edits. If you installed a previous private version, use its original rollback tool. Restore before updating ComfyUI. Recheck whether upstream still needs a fix after the update.

## Scope and support

This is an unofficial, build-specific workaround. It does not disable garbage collection or suppress warnings.
