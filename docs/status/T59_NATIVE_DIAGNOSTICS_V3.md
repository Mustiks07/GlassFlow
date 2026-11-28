# T59 Windows frozen artifact evidence

GPT-6.2 Astra, 2026-11-29. Packaging implementation checkpoint `737441f3bb7fa3a6ec99058cd50cbaf263412bd1`. The historical reference is the unmodified onedir bundle built from `92beb00`. Results below apply to the independently staged derivative on this Windows machine. The integration owner runs the acceptance checks again against the exact newly built candidate.

## Historical reproduction and files

The original strict content scan reported 102 local-path findings and 12 packaged migration caches. A single finding can represent numerous compiler strings. The original report is `Genezis/output/night-integration-2026-11-29/historical-scanner-diagnostic-v3.json`. Only relative filenames, counts and SHA-256 digests are used in the public evidence.

The byte origin for the 86 affected Windows binaries was verified against the installed, locked wheels or the pinned UV CPython 3.12.11 Windows AMD64 distribution. The catalog lists the relative filenames, byte sizes, exact pre/post hashes and changed field counts. All 86 had an empty PE certificate table and Windows returned `NotSigned`. Every executable section was byte-identical. Windows ImageHlp independently verified all 51 nonzero PE checksums, and the other 35 remained zero.

| Confirmed field type | Count |
| --- | ---: |
| C/C++/Cython and NUL-terminated compiler source filenames | 1,318 |
| Rust source slices with a relocation-backed pointer and the corresponding length | 300 |
| NUL-terminated PDB filename inside an RSDS CodeView debug record | 26 |
| Exact public CPython example inside frozen stdlib data in python312.dll | 2 |

The staged transformation replaces the local build-profile prefix with equal-length relative text. It checks the source filename, data-section permissions, start and end of each field, PE directories, relocation slots and relocations targeting the interior of modified bytes. CodeView locations come from debug-directory entries. Rust nonterminated fields require their original length in a pointer/length pair. Only exactly cataloged binaries with matching **input and output** hashes and field counts can produce derivatives. A release scan still examines all resulting bytes on its own.

The other affected inputs were two wheel-construction command receipts, cached migration bytecode and the CPython example inside the stdlib ZIP. The new data collection includes the migration Python source and the required cutting SQL. The stdlib change is bound to the full public splitroot documentation string (510 bytes, SHA-256 `22b6547d11d1b53f8279a182153db0d4c2ec210e6c340d1621eeea58bfb5edd6`). Both halves of its illustrative example receive a length-preserving substitution. Verify the source text in [CPython 3.12.11 ntpath.py](https://github.com/python/cpython/blob/v3.12.11/Lib/ntpath.py).

PyInstaller already generates relative code-object filenames. Reading the actual historical derivative with `packaging/check_code_filenames.py` found 155 stdlib modules with 2,646 nested code objects and 3,993 PYZ modules with 92,836 code objects. All checked filenames were relative. The regular artifact scanner cannot decompress PyInstaller's embedded PYZ itself. The separate filename audit opens the actual archive using PyInstaller's reader and checks every code object's filename, including nested functions.

## Independent copy and executable smoke

The private reports beside the cutting worktree are `.qa/native-smoke-02-runtime.json`, `.qa/native-smoke-02-scan.json` and `.qa/native-staged-inputs/native-diagnostics.json`. The original and derivative file-content inventory digests cover a sorted mapping of every relative filename to its SHA-256.

| Evidence | Result |
| --- | --- |
| Original 1,427-file inventory, before and after smoke | `a4c137d24af1e46e82e4608f96b28e766d2954bf0640a5264ff99f189b0fe1b7` |
| Historical derivative, 1,413 files | `7fbc7d8b39c829502ee8cf29861836c7d04451c00352adfd3d921e26a9b2294c` |
| Unchanged historical GlassFlow.exe SHA-256 | `3970e6a2ff03bf30e73fbc31266f16e5618d9d1639319b3fe53831efac7b822e` |
| File differences | 86 unsigned native data derivatives and one stdlib ZIP. Removed 12 caches and two packaging receipts. All other filenames and bytes matched. |
| Full independent strict scan | 1,413 files, zero findings, 12.28 s |
| Frozen worker | SciPy MILP = 2, OR-Tools CP-SAT = 2, OPTIMAL in the frozen GlassFlow.exe child |
| Actual GUI executable with private local data and browser suppressed | Ready and front page returned HTTP 200. Seven original inputs imported, including 200 stock rows, 298 order rows and 700 applications. The asynchronous CRM job completed with 25 rows. |
| Shutdown and restart | Session-authenticated shutdown succeeded. The restarted application served the saved dataset. Zero new migration caches appeared in that test. |
| Regression checks | Six passed on this Windows host. Includes independent ImageHlp checksum, signed/catalog-signed rejection, executable-section rejection, unknown input and output digests, staged ZIP and migration preservation, and recursive filename audit. |

The historical program bytes and the existing installation remained untouched. This smoke exercised the checked derivative on the local system. A clean-machine launch and the newly linked executable still require their own records.

## Rebuild and release checks

Build on Windows with the locked Python environment and the normal application build command. The spec stages approved inputs under `build/glassflow-public-inputs`. `native-diagnostics.json` and `public-metadata.json` record input/output evidence outside the runtime bundle. Obtain a new review and catalog for any version whose digest differs.

```powershell
uv run pytest -q tests/cutting/test_frozen_packaging_inputs.py
uv run python packaging/check_code_filenames.py dist/GlassFlow/GlassFlow.exe
uv run python scripts/scan_release.py dist/GlassFlow
uv run python scripts/smoke_frozen.py --exe dist/GlassFlow/GlassFlow.exe --report .qa/new-frozen-smoke.json
```

A source rebuild is a separate maintenance option for changed vendor versions or signed inputs. Use a non-profile source and temporary directory, pin compiler, generators, headers and dependencies, and compare native tests before replacing a dependency. Rust provides prefix remapping. MSVC can embed a basename in the PDB reference. GCC has source and macro prefix-map options. Cython-generated traceback string literals also depend on the generator's source paths, which must be neutral at generation time. These switches were researched, and a full vendor rebuild was not performed here. [Rust compiler path remapping](https://doc.rust-lang.org/rustc/remap-source-paths.html) · [MSVC PDB alternate path](https://learn.microsoft.com/en-us/cpp/build/reference/pdbaltpath-use-alternate-pdb-path?view=msvc-170) · [GCC preprocessor options](https://gcc.gnu.org/onlinedocs/gcc/Preprocessor-Options.html)
