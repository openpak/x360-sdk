# Deploy: x360-sdk

## Building

The toolchain is GCC 15, binutils and newlib for `powerpc-xsdk-elf`, built in WSL Debian by
`tools/toolchain/build.sh` (its specs and patches say what differs from a stock build) and installed at `~/xsdk-gcc`.
Then, in the repository:

```
make
```

That makes `build/libxsdk.a` and the test title, `build/xsdk_test.xex`, as well as the bring-up probes. A title links
its own objects and `libxsdk.a` with `src/xsdk.ld`, which starts it at `xsdk_start` in the library, then packs the ELF
with `tools/elf2xex.py`; vulkan4xenon's Makefile does it that way. CMake projects get the same through
`-DCMAKE_TOOLCHAIN_FILE=cmake/xsdk.cmake` and `xsdk_add_xex(<target>)`; `make cmake_check` builds a title that way.

## Testing

For experimental resident-module bring-up, `tools/elf2xex.py --dll --image-base
0x91000000` sets the XEX and PE DLL flags and packages an ELF linked at that exact
base. Supply a module linker script and loader entry point; do not link the title's
`xsdk_start`. This does not generate relocations or prove DashLaunch compatibility.
The default title path and `0x82000000` base are unchanged. Host packaging checks:
`python3 -m unittest discover -s tests -p test_elf2xex.py -v`.

`build/xsdk_test.xex` runs every test in one title and writes a pass or fail line for each to `game:\xsdk_test.log`; each title's log is named after its `.xex`. Copy it to the console, launch it from the dashboard, and read the log. Xenia Canary serves for quick crash and smoke checks, but the console decides.
