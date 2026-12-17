# Changelog

## [0.2.2](https://github.com/dreadster3/pygoerrors/compare/v0.2.1...v0.2.2) (2026-12-17)


### Bug Fixes

* **cache:** default to a bounded LRU cache ([#34](https://github.com/dreadster3/pygoerrors/issues/34)) ([97f339f](https://github.com/dreadster3/pygoerrors/commit/97f339f6f5a0d65b9a22cde08474d3599155677e))
* **cache:** distinguish missing entries and argument types ([#27](https://github.com/dreadster3/pygoerrors/issues/27)) ([6ccc47e](https://github.com/dreadster3/pygoerrors/commit/6ccc47ee7e701f33cf2bc4d585bc9e34bb68476c))
* **errors:** ignore non-callable unwrap attributes ([#29](https://github.com/dreadster3/pygoerrors/issues/29)) ([90ae493](https://github.com/dreadster3/pygoerrors/commit/90ae493f2fc1fc1c0c410177b5862df978f228f8))
* **errors:** render deeply nested joins iteratively ([#28](https://github.com/dreadster3/pygoerrors/issues/28)) ([638fd4c](https://github.com/dreadster3/pygoerrors/commit/638fd4c93e6d400e9617b800dd9852a29ad7206d))
* **iterators:** treat NotSet as a nil sentinel ([#30](https://github.com/dreadster3/pygoerrors/issues/30)) ([269b6f6](https://github.com/dreadster3/pygoerrors/commit/269b6f60e286e4b80f002f738fe8801e2a15b68d))


### Documentation

* clarify error inspection and release lockfile checks ([#31](https://github.com/dreadster3/pygoerrors/issues/31)) ([2dfc8fe](https://github.com/dreadster3/pygoerrors/commit/2dfc8fe5189dc2a89d3c7feeea592ecf192c6d1e))
* **readme:** add runnable usage examples ([#33](https://github.com/dreadster3/pygoerrors/issues/33)) ([94c13a2](https://github.com/dreadster3/pygoerrors/commit/94c13a252d545df07e552a9a7aa827cdf9d7961f))

## [0.2.1](https://github.com/dreadster3/pygoerrors/compare/v0.2.0...v0.2.1) (2026-12-15)


### Bug Fixes

* **cache:** isolate functions and store only successes ([#22](https://github.com/dreadster3/pygoerrors/issues/22)) ([23dc6db](https://github.com/dreadster3/pygoerrors/commit/23dc6db3dc1b193972c208f021dc056ec75bd586))
* **format:** preserve arguments and literal wrapped messages ([#25](https://github.com/dreadster3/pygoerrors/issues/25)) ([c40fd7e](https://github.com/dreadster3/pygoerrors/commit/c40fd7e337f0fe6b535d94fcc026f7a31edd852d))
* **iterators:** capture iterable initialization failures ([#23](https://github.com/dreadster3/pygoerrors/issues/23)) ([c9f0f9b](https://github.com/dreadster3/pygoerrors/commit/c9f0f9b889f9e0347717cbf70315a712d491eb0d))
* **types:** expose optional to_errors results ([#20](https://github.com/dreadster3/pygoerrors/issues/20)) ([ae28d7a](https://github.com/dreadster3/pygoerrors/commit/ae28d7a470995530e7a5a35cc03d26c2d8a3ef99))
* **types:** expose optional to_errors results ([#21](https://github.com/dreadster3/pygoerrors/issues/21)) ([ec95eca](https://github.com/dreadster3/pygoerrors/commit/ec95ecac8a2bcb27e448a9f87c468a291d6e32ac))


### Documentation

* **release:** refresh the lockfile before merging ([#24](https://github.com/dreadster3/pygoerrors/issues/24)) ([be1464d](https://github.com/dreadster3/pygoerrors/commit/be1464d57b36503574d273d9925dac744ae63ef8))
