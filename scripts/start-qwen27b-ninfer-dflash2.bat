@echo off
setlocal
rem ============================================================================
rem Qwen3.8-27B via NInfer-3090 v0.24.0 - DFlash2 Mode (Fastest Single Stream)
rem Set AIMODELS_ROOT to override the default F:\AIModels folder.
rem ============================================================================

if "%AIMODELS_ROOT%"=="" set "AIMODELS_ROOT=F:\AIModels"
set "NINFER_DIR=%AIMODELS_ROOT%\engines\ninfer-3090"
set "NINFER_MODEL=%AIMODELS_ROOT%\models\qwen38-27b-abliterated-ninfer\swift_1_5_qwen3_8_27b.ninfer"
set "NINFER_SPEC=dflash2"
set "NINFER_GRAFTS=off"
if "%NINFER_HOST%"=="" set "NINFER_HOST=127.0.0.1"
if "%NINFER_PORT%"=="" set "NINFER_PORT=8088"

rem Host RAM cache bounds for a 32 GB system: max 4 GiB, keep at least 8 GiB free
if "%NINFER_AUTO_HOST_CACHE%"=="" set "NINFER_AUTO_HOST_CACHE=on"
if "%NINFER_HOST_CACHE_MAX_MIB%"=="" set "NINFER_HOST_CACHE_MAX_MIB=4096"
if "%NINFER_HOST_CACHE_RESERVE_MIB%"=="" set "NINFER_HOST_CACHE_RESERVE_MIB=8192"

rem Mixed-precision KV cache: 12 layers at rk4v4, last 4 outlier layers at INT8
rem Mean-centered KV (--kv-value-means auto) is active by default in NInfer v0.24.0
if "%NINFER_KV_DTYPE%"=="" set "NINFER_KV_DTYPE=rk4v4x12,int8x4"

rem Persistent NVMe prefix store and loop/tool guards
if "%NINFER_CONTEXT_STORE%"=="" set "NINFER_CONTEXT_STORE=%AIMODELS_ROOT%\.cache\ninfer-ctx"
if "%NINFER_CONTEXT_STORE_MAX_GIB%"=="" set "NINFER_CONTEXT_STORE_MAX_GIB=16"
if "%NINFER_CONTEXT_STORE_IDLE_SECONDS%"=="" set "NINFER_CONTEXT_STORE_IDLE_SECONDS=10"
if "%NINFER_REASONING_LOOP%"=="" set "NINFER_REASONING_LOOP=conclude"
if "%NINFER_TOLERANT_TOOL_CALLS%"=="" set "NINFER_TOLERANT_TOOL_CALLS=on"

if not exist "%NINFER_MODEL%" (
  echo [ERROR] Model file not found: %NINFER_MODEL%
  exit /b 1
)

echo Starting Qwen3.8-27B (DFlash2 mode) at http://%NINFER_HOST%:%NINFER_PORT% ...
pushd "%NINFER_DIR%"
call run.bat qwen38-27b
popd
