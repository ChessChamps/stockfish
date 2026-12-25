# Building Stockfish 19 for Chess Champs

## Fetch the network and verify the checkout

From the repository root, use a POSIX shell (Git Bash on Windows), curl, either sha256sum or shasum, and Python 3.9 or newer.

```sh
./fetch-net.sh
python3 mobile.py
```

The script downloads `Upstream/nn-1a298aa575a0.nnue` from Stockfish and falls back to the official networks repository. It installs the file only after its full SHA-256 matches [SHA256SUMS](SHA256SUMS). A valid local copy is reused without a download. Git ignores the network and temporary downloads.

For an offline build, place a verified copy at the same path or use the recovery tool below. No network connection is needed once the file is in place.

On Windows use `python` for `python3`. The check compares every mirrored source file with the archive and verifies the checksums, including the 98,511,183-byte network. [RecoverNetwork.py](RecoverNetwork.py) can also recover and verify the embedded network from a local native binary, APK or AAB.

## Android

Use Android NDK r27c (27.2.12479018), CMake 3.22.1 and Ninja. Set `ANDROID_NDK_HOME` to the NDK root and put CMake and Ninja on your PATH. Run in PowerShell.

```powershell
foreach ($abi in 'arm64-v8a','armeabi-v7a') {
    cmake -S . -B "out/$abi" -G Ninja "-DCMAKE_TOOLCHAIN_FILE=$env:ANDROID_NDK_HOME/build/cmake/android.toolchain.cmake" "-DANDROID_ABI=$abi" -DANDROID_PLATFORM=android-25 -DANDROID_STL=c++_static -DANDROID_SUPPORT_FLEXIBLE_PAGE_SIZES=ON -DCMAKE_BUILD_TYPE=Release
    if ($LASTEXITCODE) { throw "Configuration failed for $abi" }
    cmake --build "out/$abi" --parallel 6
    if ($LASTEXITCODE) { throw "Build failed for $abi" }
    python RecoverNetwork.py "out/$abi/libStockfishLib.so"
    if ($LASTEXITCODE) { throw "Network verification failed for $abi" }
}
```

Each output is `out/<abi>/libStockfishLib.so`. Use the NDK's `llvm-readelf -lW` to check the LOAD segment alignments and `llvm-nm -D --defined-only` to compare exports with [exports.map](exports.map).

## iOS

Use a new output directory. This step works without Xcode.

```sh
python3 mobile.py --ios out/ios
```

The device build compiles the 25 listed sources and `Bridge.cpp` directly into the host framework. The staged `ChessStockfish/src` directory includes all required headers and the iOS change to `shm.h`. Keep the network at the output root and compile from that directory so the assembler can find it. Apply these per-file flags to all 26 units.

```text
-std=gnu++17 -DNDEBUG -DIS_64BIT -DUSE_NEON=8 -DUSE_POPCNT -fexceptions -fcxx-exceptions -fvisibility=hidden -fvisibility-inlines-hidden
```

For an independent ARM64 compile check on a Mac with Xcode and the iPhoneOS SDK, use a separate directory.

```sh
python3 mobile.py --ios out/ios-check --compile
xcrun nm -gU out/ios-check/libStockfishLib.a | grep ' _cpp_'
```

The optional archive is for checking the engine on its own. The shipping integration compiles the source files directly.

## Calling the bridge

Serialize all calls. Initialize with the starting position or a legal six-field FEN. Input skill ranges from −20 to 20 and maps to levels 0 through 20. The search budget is 1 to 5,000 milliseconds. Square indices run from a1 = 0 to h8 = 63. Record each played move, including any search reply chosen by the caller. A search returns the [Stockfish move encoding](src/types.h) or zero when no reply is available. Castling uses the rook's square as the encoded destination. Wait for any running search to finish before releasing the engine.

## License and credits

Copyright © 2004–2026 The Stockfish developers. Stockfish derives from Glaurung 2.1. The engine, Chess Champs native bridge and mobile build helpers are available under the [GNU General Public License, version 3 or later](COPYING), without warranty. See [AUTHORS](AUTHORS), the [upstream acknowledgements](Upstream/README.md#acknowledgements) and the [incbin notice](src/incbin/UNLICENCE). Network training used data supplied by the [Leela Chess Zero project](https://storage.lczero.org/files/training_data) under the [Open Database License](https://opendatacommons.org/licenses/odbl/odbl-10.txt).
