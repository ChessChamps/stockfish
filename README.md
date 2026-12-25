# Stockfish in Chess Champs

This repository contains the complete source code of the chess engine that ships in [Chess Champs](https://chessgame.online/) for iOS, iPadOS and Android.

The engine is [Stockfish](https://stockfishchess.org/) 19, unmodified apart from the changes listed below. Stockfish is free software by the Stockfish developers (see [AUTHORS](AUTHORS)), licensed under the GNU General Public License version 3 or later. This repository is distributed under the same license. See [COPYING](COPYING).

## Upstream version

- Source — [official-stockfish/Stockfish](https://github.com/official-stockfish/Stockfish)
- Tag — [`sf_19`](https://github.com/official-stockfish/Stockfish/tree/edb0d9db6731067ec50ce619ff372b463bc4dd5d) at `edb0d9db6731067ec50ce619ff372b463bc4dd5d`
- Neural network — [`nn-1a298aa575a0.nnue`](https://tests.stockfishchess.org/api/nn/nn-1a298aa575a0.nnue), unchanged. See [training credits](Upstream/README.md#acknowledgements).

## Changes to Stockfish

The engine runs inside the app process. The mobile integration was added on December 22, 2026.

| File | Change |
| --- | --- |
| [Bridge.cpp](Bridge.cpp) | Exposes nine native functions for position setup, moves, undo, search and cleanup. |
| [Sources.txt](Sources.txt) | Selects 25 engine files. The mobile builds use the bridge in place of the command-line entry point. |
| [CMakeLists.txt](CMakeLists.txt), [exports.map](exports.map) | Build the Android library with 16 KB alignment and export the bridge functions. |
| [src/shm.h](src/shm.h) | The iOS build removes the Apple condition from the Unix shared-memory guard to use process-local storage. [mobile.py](mobile.py) applies this change to the build copy. |

Every file in [src](src) matches the upstream `sf_19` tag. To check for differences, run these commands from the repository root.

```sh
git clone --depth 1 --branch sf_19 https://github.com/official-stockfish/Stockfish.git
diff -r Stockfish/src src
```

An empty diff means the source trees match.

## Building

Download the evaluation network (about 94 MiB) before the first build.

```sh
./fetch-net.sh
```

The script verifies the full [SHA-256](SHA256SUMS) and keeps a local copy outside Git. Both mobile builds embed the network for offline play.

**Android** — Use CMake and the Android NDK to build `libStockfishLib.so` for ARM64 and ARMv7.

**iOS** — Run `python3 mobile.py --ios out/ios` to prepare the sources for Xcode. The app compiles them directly into its framework.

See [BUILDING.md](BUILDING.md) for commands, compiler flags and verification.

## Contact

For questions about this code, contact [Chess Champs support](https://chessgame.online/support/).
