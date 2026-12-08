---
name: auto-commit
description: >-
  Use this skill to perform a git commit with an automatically generated commit message based on the staged changes in the current repository.
---

# Auto Commit Skill

Follow these steps to perform a git commit with an automatically generated commit message based on the staged changes. To ensure a seamless CLI experience, gather all required information at once and minimize user interaction.

## Steps

1. Immediately run the necessary commands (e.g., `git status`, `git diff --staged`, and `git log -n 5`) at once to gather the full git information summary needed. Do not ask for user confirmation before gathering this information.
2. If there are no staged changes, inform the user to stage changes first and stop.
3. Based on the staged changes and repository context, generate a highly detailed, descriptive commit message. Follow conventional commit guidelines (e.g., `feat: ...`, `fix: ...`), but ensure the body of the message explains the *impact* and the *why* of the changes. The message must contain enough relevant information and context so that reviewers can fully understand the technical depth, impact, and value of the work.
   - **Strictly prohibit vault lingo:** Never use vault-internal terms, IDs, or taxonomy (e.g., `D1`, `D6`, `D18`, `Stage 2`, `Stage 3`, `Wave 1`, `Wave 2`, `V-R1`, `PR-TF.0..3`). Do not reference vault paths, note names, wikilinks (`[[...]]`), or "the vault". Always translate changes into clear, self-contained engineering descriptions.
   - **No attribution lines:** Never include `Co-Authored-By`, session links, or AI attribution tags.
4. Present the proposed commit command and message to the user, and explicitly ask them to review, approve, or provide edits. **Do not run the commit command until the user has confirmed. This should be the only interactive prompt.**
5. Once the user approves or provides their edits, execute the commit using the finalized message:
   `git commit -m "<final message>"`
   *Note: Ensure proper escaping of quotes if the message is multi-line, or write the message to a temporary file and use `git commit -F <file>` to avoid bash syntax errors.*
6. Inform the user that the commit was successful and display the commit hash.
