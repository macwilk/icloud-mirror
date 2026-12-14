# icloud-mirror

A copy of a folder in iCloud Drive, without iCloud syncing the folder itself. It's made for code: git rewrites files
under `.git` constantly, and when iCloud syncs a repo it keeps both versions of a file it sees change twice, as
`main 2` or `index 2`, which breaks git with errors like `fatal: bad object refs/heads/main 2`. Here the folder stays
out of iCloud sync, and every hour its copy in iCloud Drive is brought up to date.

## How it works

Each backup makes the copy match the folder: new and changed files are copied, and anything that isn't in the folder
is deleted from the copy, including the conflict copies iCloud makes in it. Dependency folders and caches
(`node_modules`, virtualenvs, `.next`, `.terraform` and the like) are left out. A backup stops without touching the copy
when the folder is missing or has no `.icloud-mirror-source` file in it, so a different folder at the same path, like
one iCloud restores under the same name, can't empty the copy. One backup deletes at most 5,000 files, leaving the rest
to later ones.

## Running it

1. If the folder is in Documents or Desktop with iCloud's Desktop & Documents sync on, take it out of sync. First check
   nothing in it is only in iCloud: this prints nothing once every file is downloaded.

   ```sh
   find ~/Documents/code -flags +dataless
   xattr -w 'com.apple.fileprovider.ignore#P' 1 ~/Documents/code
   ```

2. Mark the folder as the one to back up:

   ```sh
   touch ~/Documents/code/.icloud-mirror-source
   ```

3. Make the folder the copy goes in:

   ```sh
   mkdir -p ~/Library/Mobile\ Documents/com~apple~CloudDocs/Backups/code
   ```

4. Name both folders, in the shell or in a `.env` next to [compose.yaml](compose.yaml), and start it:

   ```sh
   SOURCE_FOLDER=~/Documents/code
   BACKUP_FOLDER="~/Library/Mobile Documents/com~apple~CloudDocs/Backups/code"
   ```

   ```sh
   docker compose up -d
   docker compose logs -f
   ```

`docker compose run --rm icloud-mirror --dry-run` lists what the next backup would change, without changing anything.
`--once` backs up once and exits.

## Settings

[config.example.yml](config.example.yml) lists every setting with its default. Set them in the environment, with JSON
for lists, or in a `config.yml`: `./config.yml`, `$XDG_CONFIG_HOME/icloud-mirror/config.yml` or `--config path`.

```sh
INTERVAL=1800
EXCLUDE='["node_modules", ".venv", "dist"]'
```

## Development

```sh
uv sync
uv run ruff format --check && uv run ruff check && uv run ty check && uv run pytest
```

The tests run the real rsync on temporary folders, so they need it installed.

Releases: `uv version --bump minor`, commit, then push a `v<version>` tag. The release workflow checks the tag
matches, publishes the image for amd64 and arm64 to `ghcr.io/macwilk/icloud-mirror`, and creates the GitHub release.

## License

[AGPL-3.0](LICENSE)
