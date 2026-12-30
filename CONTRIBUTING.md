# Working on TravelCanary

[Research citations and technical reports](PAPERS.md) · [Publication procedure](docs/publication.md)

## Make commands

[Hypertrial Make v1.0.0](https://github.com/hypertrial/standards/blob/v1.0.0/standards/make.md) (Hypertrial Standards `v1.0.0`, commit `e44c167649320672768e64fca5f4fce2982dd09a51a18539b6240d161cfdcd06`) commands are listed by `make help`. Use `make format-check`, `make lint`, `make typecheck`, `make test`, `make prove`, `make check` and `make audit` as needed. The optional `make baseline` needs the separately supplied historical CSV. The clean checkout gate `scripts/verify` uses synthetic data and requires registry access for npm audit. Run `scripts/verify-fast` during development. Original-source checks run separately. Its extension rules and the other v1 standards are not yet assessed here.

The reviewed publication binds the exact README bytes. Keep changes to setup instructions and research citation links here until a new edition is approved. The Make standard above supersedes the version named in that archived README.
