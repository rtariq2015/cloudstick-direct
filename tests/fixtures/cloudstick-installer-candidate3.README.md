# Accepted native installer fixture

This is the unchanged public `v0.6.0+candidate3` release package, retained so
disposable native-staging tests work from a clean checkout without downloading
or fabricating a replacement archive. It is never installed by these tests.

- Archived origin — `v0.6.0+candidate3`. The [verified fixture](cloudstick-installer_0.6.0+candidate3_all.deb) stays in this repository for offline builds.
- Size: 348340 bytes
- SHA-256: `cc2dd652efc6b19125027bbf8ffcb8e83d1b188ddcf0d3359d419988c228e791`
- It contains the accepted inert installer and original public payload, no device
  credentials, private signing material or user data. The laptop helper's product
  inventory excludes this test-fixture directory.
