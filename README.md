# ID52Mod

Independent, experimental research toolkit for the original Icom ID-52A/ID-52E handheld radio. The long-term goal is non-RF user-interface customization and better tooling, not a ready-to-flash custom firmware.

## Current status

Firmware 1.27: all four components extracted offline; per-component MD5 and decoded SHA-256 recorded. No modified firmware has been built or tested on hardware.

## Reproduce

Obtain the original firmware ZIP from the [Icom support page](https://www.icomjapan.com/support/firmware_driver/4273/) and save it locally. Verify that the extracted DAT SHA-256 matches [the reference manifest](manifests/52E127.json).

```sh
python3 tools/id52_unpack.py /path/to/52E127.zip work/1.27
diff -u manifests/52E127.json work/1.27/manifest.json
```

See [initial research notes](docs/research-1.27.md) for offsets, confirmed evidence, open questions and next steps.

Do not flash experimental outputs. Do not redistribute proprietary firmware or extracted images. Work with your own official firmware locally. No affiliation with Icom.

The unpacker builds on SQ6EMM's public Icom firmware research; see [third-party notice](THIRD_PARTY_NOTICES.md).
