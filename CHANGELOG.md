# Changelog

## [0.3.0](https://github.com/dreadster3/pygoerrors/compare/v0.2.2...v0.3.0) (2026-12-18)


### ⚠ BREAKING CHANGES

* **errors:** Supported container annotations now return an empty container instead of None on failure. Pass default=None to preserve the previous behavior.
* **errors:** Scalar-annotated functions now return their zero value instead of None on failure. Pass default=None to preserve the previous behavior.

### Features

* **errors:** add async exception conversion decorator ([#36](https://github.com/dreadster3/pygoerrors/issues/36)) ([55fd33b](https://github.com/dreadster3/pygoerrors/commit/55fd33b7e2c7eb91ee55bbb0dae1c0ef0f60dace))
* **errors:** add empty container defaults ([#41](https://github.com/dreadster3/pygoerrors/issues/41)) ([2f4c608](https://github.com/dreadster3/pygoerrors/commit/2f4c608d2e0b0eb2143cae22a73054320d979a9c))
* **errors:** add typed defaults for exception adapters ([#39](https://github.com/dreadster3/pygoerrors/issues/39)) ([8ff38cc](https://github.com/dreadster3/pygoerrors/commit/8ff38ccc9d07e708137b465d2804452c5e7a53c7))
* **errors:** support fallback factories in exception decorators ([#42](https://github.com/dreadster3/pygoerrors/issues/42)) ([8ec8a21](https://github.com/dreadster3/pygoerrors/commit/8ec8a213654b04b7636e43525c9f0ee2d265a606))


### Bug Fixes

* **cache:** preserve function namespaces across serialization ([#48](https://github.com/dreadster3/pygoerrors/issues/48)) ([d4f4656](https://github.com/dreadster3/pygoerrors/commit/d4f465660929c5dfb2729c78f1e70fa06f91e0f1))
* **cache:** preserve keyword order in cache keys ([#47](https://github.com/dreadster3/pygoerrors/issues/47)) ([f493cb9](https://github.com/dreadster3/pygoerrors/commit/f493cb97100f5cf814562828ec081878876fc9b1))
* **cache:** type hashable cache key arguments ([#40](https://github.com/dreadster3/pygoerrors/issues/40)) ([f41efd6](https://github.com/dreadster3/pygoerrors/commit/f41efd674bd1673950c6e6b6ca30f59a036bca5f))
* **errors:** handle exceptions with unprintable messages ([#35](https://github.com/dreadster3/pygoerrors/issues/35)) ([bae287e](https://github.com/dreadster3/pygoerrors/commit/bae287ef4f32407e16116f2ae908390dbfd7dfad))
* **errors:** preserve defaults for marked coroutine factories ([#54](https://github.com/dreadster3/pygoerrors/issues/54)) ([d9ac1e5](https://github.com/dreadster3/pygoerrors/commit/d9ac1e52144052123b1be0e1f503ddb8c98a07ef))
* **errors:** preserve defaults with deferred parameter annotations ([#51](https://github.com/dreadster3/pygoerrors/issues/51)) ([eb7636b](https://github.com/dreadster3/pygoerrors/commit/eb7636b8414f22c1f7d9bc2d67fd8a181ae648b1))
* **errors:** preserve typed defaults for annotated and async results ([#46](https://github.com/dreadster3/pygoerrors/issues/46)) ([9237320](https://github.com/dreadster3/pygoerrors/commit/92373204687f6d5c92af5bef2022d92db0aadb3a))
* **errors:** resolve generic and quoted return annotations ([#52](https://github.com/dreadster3/pygoerrors/issues/52)) ([a926b23](https://github.com/dreadster3/pygoerrors/commit/a926b23f479b48322b43248c53d815706ba1679a))
* **errors:** resolve return annotations independently ([#45](https://github.com/dreadster3/pygoerrors/issues/45)) ([2f00b52](https://github.com/dreadster3/pygoerrors/commit/2f00b52490aba97adfb411d310c4c97b2e45926e))
* **errors:** type supported decorator invocation forms ([#49](https://github.com/dreadster3/pygoerrors/issues/49)) ([9747741](https://github.com/dreadster3/pygoerrors/commit/9747741ba25af485d643ccaf5837d3fbd4dfb50c))
* **release:** test the release tag before publishing ([#50](https://github.com/dreadster3/pygoerrors/issues/50)) ([b72589c](https://github.com/dreadster3/pygoerrors/commit/b72589cb63af09b736661d1e5bb296acb1897136))


### Documentation

* **cache:** show how to invalidate custom caches ([#37](https://github.com/dreadster3/pygoerrors/issues/37)) ([7028c93](https://github.com/dreadster3/pygoerrors/commit/7028c933241c9c3d6eb5c2d6da865ced9feae64c))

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
