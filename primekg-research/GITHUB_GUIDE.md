# Put the project in your shared GitHub repository

Use your existing team repository. Keep its history and existing files. The prepared `primekg-research` folder can be added as one new subfolder, avoiding conflicts with an existing top-level README or your mentor’s earlier code.

## 1 Open the collection on your computer

Download `PrimeKG_Shared_Project.zip` and `Earlier_Project_Files.zip`. On a Mac, double-click each ZIP in Downloads. Move the resulting `Earlier_Project_Files` folder into the `archive` folder inside `PrimeKG_Shared_Project`. Then move `PrimeKG_Shared_Project` to Documents or a research folder and double-click its `START_HERE.html`. The two downloads together restore the complete collection in one folder.

The complete collection contains all 90 project files recovered for this handoff, including duplicate historical copies preserved at their original relative paths. It covers the saved PrimeKG/MOTIF project and earlier cold-drug/EvidenceDrop materials. It excludes unrelated SafeCut-only work and local Python installations. The preserved `PrimeKG_pilot_studies_reviewed.zip` also contains `PrimeKG_pilot_studies/kg.csv`: 981,751,236 bytes (about 982 MB) when extracted. That raw data is retained in the archive; it is not in the Git working folder. Historical ZIPs are preserved as supplied, including any historical intermediate files. It is an organized snapshot, not an automatic live sync with this conversation.

| Folder | Purpose | Put it in normal Git history? |
| --- | --- | --- |
| `primekg-research` | Current code, protocols, results tables, reduced input data, teaching documents and student tools | Yes, with the included `.gitignore` |
| `large_files` | Companion ZIP holding saved trained checkpoints | Use a GitHub Release asset |
| `archive` | Unchanged original documents and experiment ZIPs | Keep as historical download or Release asset |
| `File_Inventory.csv` | Original filenames, versions, byte sizes and SHA256 identities | Reference inventory; not required for training |

If you only need the Git working folder, download `PrimeKG_GitHub_Ready.zip` instead. Students who run saved adapted models will also need `PrimeKG_Runtime_Assets.zip`. The main project download already includes both.

## 2 Understand the size limits

The original 90 files total **683,947,249 bytes, about 684 MB** before adding the organized working copy and guides. The two complete-collection downloads total approximately 735 MB; they are separated so each is below 500 MB. The largest original ZIP is **205,456,693 bytes**, approximately 196 MiB. It cannot be stored as one normal Git file. Uploading a large ZIP also hides the code inside it from ordinary file review.

GitHub documents a 25 MiB per-file limit for browser file uploads, warns above 50 MiB for normal Git files, blocks files above 100 MiB, and enforces a 2 GB push limit. These are distinct limits: a small total push can still fail because one file is too large. See the official sources below.

The prepared working folder excludes checkpoint binaries, raw `kg.csv`, archives, environments and caches from normal Git tracking. Its measured size is in `PACKAGE_SIZES.json` in the complete collection. One ordinary push of that working folder should be manageable on a normal connection; existing repository contents and history still matter.

Use GitHub Releases for the companion checkpoint ZIP and, if useful, the complete historical download. GitHub currently documents a limit of less than 2 GiB per Release asset. Git LFS is another option for large tracked binaries, but introduces storage/bandwidth management; it is unnecessary for this first code upload.

## 3 Use GitHub Desktop on your Mac

1. Sign in to GitHub Desktop using the account with access to the existing repository.
2. Choose **File → Clone Repository**. Select the repository, or use its URL. Choose a local folder and clone it. Cloning downloads the existing history; it does not create a second remote repository.
3. Create a branch named `project-handoff` using **Current Branch → New Branch**. A branch is a reviewable set of changes alongside the main version.
4. Open the cloned folder in Finder. Copy the entire prepared `primekg-research` folder into it, preserving the folder’s hidden `.gitignore`. Do not copy `archive` or `large_files`. If `primekg-research` already exists, stop and compare the two rather than replacing it.
5. Inspect the changes in GitHub Desktop. Code, result CSVs and documents should appear; `.pt` checkpoints, ZIPs, cache files and Python environments should not.
6. Enter a commit summary such as “Add PrimeKG research code and student guide” and commit to `project-handoff`. A commit saves the reviewed changes locally.
7. Choose **Publish branch** or **Push origin**, as shown. This uploads the branch to the existing GitHub repository.
8. Open a pull request and have a teammate review it before merging. Confirm that the file list includes `primekg-research/README.md` and the tools directory.

The packaged `.gitignore` is hidden in Finder. Copying the whole folder keeps it; selecting only visible files may omit it. Command–Shift–Period shows hidden files on a Mac. An ignore rule does not remove files that were already committed previously.

## 4 Terminal alternative

Replace `OWNER` and `REPOSITORY` below with the existing repository’s actual address. Authenticate using GitHub Desktop, GitHub CLI or your configured SSH credentials; do not paste tokens into scripts, notebooks or this chat.

```bash
git clone https://github.com/OWNER/REPOSITORY.git
cd REPOSITORY
git switch -c project-handoff
```

Copy `primekg-research` here using Finder, then run:

```bash
python3 primekg-research/tools/git_preflight.py
git status --short
git add -- primekg-research
git diff --cached --stat
git commit -m "Add PrimeKG project and student guide"
git push -u origin project-handoff
```

The preflight checks the whole current working tree for oversized prospective Git files and common credential filenames. It does not inspect historical commits or replace a comprehensive secret scanner. It never commits or pushes. Avoid `git add .` when unrelated work is present. There is no need to force-push or reinitialize your existing repository.

## 5 Share the saved models and archives

After the code is available, use the repository’s **Releases → Draft a new release** workflow. Choose a version tag corresponding to the reviewed code and attach `PrimeKG_Runtime_Assets.zip`. Describe the code commit, input identity and intended checkpoints in the release notes. Optionally attach the two collection downloads or selected original archives as additional assets.

People with read access to the repository can access its Releases. A personal ChatGPT file link does not automatically give your students access; the GitHub repository/Release is the team’s distribution point. Preserve the existing repository visibility. This handoff does not assign a new software or data license; original upstream and dataset terms still apply.

Students download the checkpoint asset, clone/pull the code and run `tools/restore_assets.py` with the local ZIP path. They do not need to commit checkpoint files. The full ~1 GB PrimeKG export is not required for the included reduced-graph demonstration.

## 6 Invite a new collaborator

For a repository owned by your personal account:

1. Open the repository on GitHub and select **Settings**.
2. Under **Access**, select **Collaborators**.
3. Select **Add people** and search using the person’s exact GitHub username or email.
4. Check the intended account, then select **Add [name] to [repository]**.
5. Ask the person to accept the invitation; sending it does not itself complete their access.

If Settings is absent, check that you are signed into the owner’s account or have the required administrative access. Organization-owned repositories may instead use team/people management and role choices; use your organization’s access procedure. These instructions do not send an invitation.

## 7 Keep the shared folder useful

Before working, pull the latest accepted changes. Give each experiment a branch and a unique identifier, retain its protocol and results note, and use pull requests for review. Do not edit large historical ZIPs to update a current result. Update the source file and its compact result tables instead.

The current presentation, experiment register and student guide belong in `primekg-research/docs` and the folder root. Historical documents are retained in `archive`, not treated as current instructions. Read `README.md` first when teaching a new student.

Official references checked for this handoff:

- Large files: https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github
- Repository limits: https://docs.github.com/en/repositories/creating-and-managing-repositories/repository-limits
- Release assets: https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases
- Clone using Desktop: https://docs.github.com/en/desktop/adding-and-cloning-repositories/cloning-and-forking-repositories-from-github-desktop
- Invite a collaborator: https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/repository-access-and-collaboration/inviting-collaborators-to-a-personal-repository
