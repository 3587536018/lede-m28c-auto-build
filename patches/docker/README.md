# Docker package integration

`package.json` pins the unmodified inputs in `coolsnowwolf/packages` commit
`bcc1adfa10c98e5183785d015e4d50ef98f04ab3`, directory `utils/dockerd`.
The byte-exact inputs are retained in `upstream/` for offline regression tests.
Their upstream license and attribution remain applicable; the Docker package
declares Apache-2.0, with Docker's upstream LICENSE installed by its source build.

The customization verifies original/patched SHA256 hashes and unique anchors
before writing any file. It changes the package install recipe itself, so both
the root filesystem and the matching `dockerd_29.6.1-1.m28c5` IPK carry the init,
firewall and storage helper, first-boot policy and nft include. The runtime directory
is made private before configuration generation, and the storage guard accepts
valid nsfs namespace records without relaxing the data partition checks.
DNS uses Docker's native resolver selection unless the user explicitly supplies
a DNS list. No DNS address is inferred from `bip`, `docker0` or LAN state.
Host networking inherits the host resolver; user-defined bridges use the
embedded resolver. The legacy default bridge filters inherited loopback DNS
and can fall back to public resolvers. Custom bridge firewall policy still
requires separate configuration and verification.
Nothing overrides `/etc/init.d/dockerd`
through the image overlay.

The nftables policy follows the actual #110 device fix. Configuration changes
are intentionally restricted to the default bridge. See `docs/DOCKER-FIREWALL.md`
for retained settings, migration and validation boundaries.
