# Contributing to Meshview Classic

First off, thanks for taking the time to contribute! ❤️  
All types of contributions are encouraged and valued. See the [Table of Contents](#table-of-contents) for ways to help and details about how this project handles contributions. Please read the relevant section before getting started — it will make things smoother for both you and the maintainers.  

The Meshview community looks forward to your contributions. 🎉

> And if you like the project but don’t have time to contribute code, that’s fine! You can still support Meshview by:  
> - ⭐ Starring the repo on GitHub  
> - Talking about Meshview on social media  
> - Referencing Meshview in your own project’s README  
> - Mentioning Meshview at local meetups or to colleagues/friends  

---

## Table of Contents

- [Code of Conduct](#code-of-conduct)  
- [I Have a Question](#i-have-a-question)  
- [What Fits Meshview Classic](#what-fits-meshview-classic)  
- [I Want to Contribute](#i-want-to-contribute)  
  - [Reporting Bugs](#reporting-bugs)  
  - [Suggesting Enhancements](#suggesting-enhancements)  
  - [Your First Code Contribution](#your-first-code-contribution)  
  - [Improving the Documentation](#improving-the-documentation)  
- [Join the Project Team](#join-the-project-team)  

---

## Code of Conduct

Meshview is an open and welcoming community. We want everyone to feel safe, respected, and valued.

### Our Standards
- Be respectful and considerate in all interactions.  
- Welcome new contributors and help them learn.  
- Provide constructive feedback, not personal attacks.  
- Focus on collaboration and what benefits the community.  

Unacceptable behavior includes harassment, insults, hate speech, personal attacks, or publishing others’ private information without permission.

---

## I Have a Question

> Before asking, please read the [documentation](docs/README.md) if available.  

1. Search the [issues list](../../issues) to see if your question has already been asked.  
2. If not, open a [new issue](../../issues/new).  
3. Provide as much context as possible (OS, Python version, database type, etc.).  

---

## What Fits Meshview Classic

Meshview Classic keeps the Meshview 3.x interface and adds selected fixes from later versions.

- **Welcome:** bug fixes, security fixes, speed, documentation, translations, and small improvements
  that fit the current pages.
- **Not planned:** the redesigned interface from Meshview 4.x.
- **Not sure, or planning something big?** Open an [issue](../../issues) first, so you don't spend
  time on something that can't be merged.

---

## I Want to Contribute

### Legal Notice
By contributing to Meshview, you agree that:
- You authored the content yourself, or it is under a compatible license and you credit its author.  
- You have the necessary rights to the content.  
- Your contribution can be provided under the project’s license.  

---

### Reporting Bugs

Before submitting a bug report:
- Make sure you’re using the [latest release](../../releases/latest). `/version` on your site shows yours.  
- Verify the issue is not due to a misconfigured environment (SQLite/PostgreSQL, Python version, etc.).  
- Search the existing [issues](../../issues).  
- Collect relevant information:  
  - Steps to reproduce  
  - Error messages / stack traces  
  - What `/version` returns, and whether you use Docker  
  - OS, Python version, and database backend  
  - Any logs. Remove passwords and keys first  

How to report:  
- Open a [new issue](../../issues/new).  
- Use a **clear and descriptive title**.  
- Include reproduction steps and expected vs. actual behavior.  

---

### Suggesting Enhancements

Enhancements are tracked as [issues](../../issues). Before suggesting:  
- Make sure the feature doesn’t already exist.  
- Search for prior suggestions.  
- Check that it fits Meshview’s scope (mesh packet analysis, visualization, telemetry, etc.).  

When submitting:  
- Use a **clear and descriptive title**.  
- Describe the current behavior and what you’d like to see instead.  
- Include examples, screenshots, or mockups if relevant.  
- Explain why it would be useful to most Meshview users.  

---

### Your First Code Contribution

We love first-time contributors! 🚀

You need Python 3.13 or newer, [uv](https://docs.astral.sh/uv/) and Graphviz.

1. Fork the repository, then clone your fork.  
2. Set up the development environment. This also creates a `config.ini` for you to edit:

   ```bash
   ./setup-dev.sh
   ```

3. Run Meshview, then open http://localhost:8081:

   ```bash
   ./env/bin/python mvrun.py
   ```

4. Create a branch from `main` and make your changes. Add a test when you fix a bug or add a feature.  
5. Run the same checks that GitHub runs:

   ```bash
   ./env/bin/pre-commit run --all-files
   ./env/bin/python -m pytest
   ```

   The PostgreSQL tests are skipped unless `TEST_POSTGRES_URL` is set. To run them, start a throwaway server with
   `docker run -d --rm -e POSTGRES_PASSWORD=test -p 127.0.0.1:55432:5432 postgres:17` and set
   `TEST_POSTGRES_URL=postgresql+asyncpg://postgres:test@127.0.0.1:55432/postgres`.

6. Push the branch to your fork and open a pull request against `main`. Say what changes and why, and
   add a screenshot if a page looks different.  

Good to know:
- Without Graphviz, the traceroute graph tests are skipped on your machine. GitHub always runs them.  
- Database changes need an Alembic migration. See [Database Changes With Alembic](docs/Database-Changes-With-Alembic.md).  
- Updating the Meshtastic protobufs? See [Updating the Meshtastic Protobufs](docs/Updating-Protobufs.md).  
- If users will notice your change, add a line under "Unreleased" in the [changelog](CHANGELOG.md).  
- If you change the API, update the [API documentation](docs/API_Documentation.md) too.  
- Bringing over a fix from the original Meshview? Link the original commit and credit its author.  

---

### Improving the Documentation

Docs are just as important as code. You can help by:  
- Fixing typos or broken links.  
- Clarifying confusing instructions.  
- Adding examples (e.g., setting up Nginx as a reverse proxy, SQLite vs. PostgreSQL setup).  
- Writing or updating tutorials.  

---

## Join the Project Team

Meshview is a community-driven project. If you consistently contribute (code, documentation, or community help), we’d love to invite you as a maintainer.  

Start by contributing regularly, engaging in issues/PRs, and helping others.  

---

✨ That’s it! Thanks again for being part of Meshview. Every contribution matters.  
