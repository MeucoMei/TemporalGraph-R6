# R13 execution copy v2: frozen sampler binding repair

The original R13 archive and extracted source remain unchanged. Its supplied `SHA256SUMS.txt` passed all 15 listed checks. This is a separate execution-only copy.

## Binding evidence

- The frozen R10 `r10.py` engine table records the original R6 sampler as `1d62d11c00e6df99d7037eee35a38e511911d58d8c59787220ae6e0c615641e2` (`OLD_SHA`).
- The hash-pinned R10-C runner checks that original value as `CAUSAL_OLD`, then updates `frozen.ENGINE` to `CAUSAL_NEW`, `77ffce66524a4e67143db15568baca335733b42a669468bf43cf54f8f9e2a5ba` (`SAMPLER_SHA`). The run05 `r6_causal` sampler file matches `SAMPLER_SHA`.
- R10-C runner SHA-256: `e7f8d2a192c0b49ab9380332dc6ed5f31dcb8cdcb07687b3d422b181ff725ed8`.
- The first execution correction (v1) incorrectly expected the *post-adaptation* `ENGINE` field to equal `OLD_SHA`. Its GPU pilot stopped at this check before GPU admission or training. The failure was retained.

## v2 correction

Only `dygformer.py` source-binding validation changed in this copy. It checks the R10-C causal source name, the runner's old and repaired hashes against R13's registered constants, the post-adaptation `ENGINE` hash against `SAMPLER_SHA`, and the actual imported run05 sampler file against `SAMPLER_SHA`. All other engine files keep exact frozen hash checks.

- Original `dygformer.py`: `D22A313552A7B232E46D0448334B740D79D5A4AB04675465120783448D78A708`
- v1 execution file: `1A16407C54D30807448BF26ECA60B2F9B8F89C58F1902272EFD3A802FCAB1A72`
- v2 execution file: `A0738DF18C764FDF2F8CA4ECF5AFB4928D3C3E3EC2215404508F532C65978A21`
- v2 passed Python compilation and synthetic self-test. The original R13 source manifest still passes 15/15; the execution copy has its own complete SHA-256 manifest.

No algorithm, data, candidate, split, feature, parameter, scoring rule, threshold, or statistical criterion changed. Formal development uses this v2 source with R10 dev-only inputs. Sealed test input remains unmounted until the six development receipts pass and the release lock is created.
