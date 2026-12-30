# Share a signed adapter

A RankSpool feed has one publisher. Readers pin its OpenSSH Ed25519 public key and can download exact versions from a directory, a loopback server or an HTTPS endpoint. The service runs on the publisher's machine. GitHub discovery is separate and never grants publishing privileges.

## Test locally in Studio

In **Packages → Signed registry**, choose **Run check**. Studio starts a temporary server on 127.0.0.1 with an automatically assigned port. A throwaway key signs a synthetic package. The check uploads it, verifies the download, reads the offline copy, withdraws the release and verifies that refreshed clients reject it. The server shuts down and the test files are removed. Existing keys, feeds, models and packages stay untouched.

## Publish the first version locally

Use Python 3.11+ and OpenSSH with `ssh-keygen -Y sign` and `-Y verify`. The example uses an existing `calendar@0.1.0` package produced by [Manage a package](studio.md#manage-a-package). Review its configuration for private paths before sharing. Keep the private key outside both the feed and the Git checkout. Generate a dedicated key once and choose a passphrase.

```sh
export FEED="$HOME/.rankspool/private-feed"
export KEY="$HOME/.ssh/rankspool-publisher"
mkdir -p "$HOME/.ssh"
ssh-keygen -t ed25519 -f "$KEY" -C rankspool-publisher
ssh-keygen -lf "$KEY.pub"
python3 -m rankspool registry publish runs/calendar --directory "$FEED" \
  --signing-key "$KEY" --license LicenseRef-Private
python3 -m rankspool registry list --url "$FEED" --public-key "$KEY.pub"
```

Supply the actual license identifier for each package. `LicenseRef-Private` is just the label in this private example. RankSpool checks identifier syntax. Review distribution rights and supply the actual terms separately.

## Serve and retrieve

Run the read-only server in one terminal. Stop it with Ctrl-C. Other local processes can read the listed packages.

```sh
python3 -m rankspool registry serve --directory "$FEED" --port 8766
```

In another terminal, set `MODEL` to the matching local model. When using another publisher's feed, obtain their public key and confirm its fingerprint through a trusted channel first.

```sh
export URL=http://127.0.0.1:8766
export PUB="$HOME/.ssh/rankspool-publisher.pub"
python3 -m rankspool registry list --url "$URL" --public-key "$PUB"
python3 -m rankspool registry fetch calendar@0.1.0 --url "$URL" --public-key "$PUB"
python3 -m rankspool registry fetch calendar@0.1.0 --url "$URL" --public-key "$PUB" \
  --offline --model "$MODEL"
python3 -m rankspool list
```

The first fetch prints a verified cache path. The second checks the cached files again and installs only if the local model fingerprint matches. Activation remains a separate decision. For a directory-only workflow, set `URL` to the feed directory and skip the server.

On a Mac, open Studio with the same feed and public key. Studio and the CLI share the local cache and installation history when they use the same RankSpool home.

```sh
RANKSPOOL_FEED="$URL" RANKSPOOL_KEY="$PUB" ./Studio.command
```

## Troubleshoot an offline fetch

`registry list` caches the signed index. Only `registry fetch` caches the files for a particular version. Use the same RankSpool home, feed address (`$URL`) and originally pinned public key (`$PUB`) for both commands. Switching from a directory to a server address selects a different cache, even for the same feed.

| CLI message | What happened | How to recover |
| --- | --- | --- |
| `rankspool: No verified registry index cached` | This cache has no verified releases to look up. | Reconnect to the trusted feed and run `registry list` without `--offline` to verify and cache its index. |
| `rankspool: Package is not cached` | The index lists this version, but its package files are missing. | Run `registry fetch` for that exact version while the feed is available. |
| `rankspool: Unknown or withdrawn release` | The cached index has no entry for that version or the publisher withdrew it. | Refresh the trusted index and check the spelling and version. Choose a release still listed. A cached copy cannot override a known withdrawal. |

With the trusted feed available, refresh the index and choose an exact key from the list. Replace the example below if needed.

```sh
python3 -m rankspool registry list --url "$URL" --public-key "$PUB"
RELEASE=calendar@0.1.0
python3 -m rankspool registry fetch "$RELEASE" --url "$URL" --public-key "$PUB"
```

Now verify both the cached index and the package with the original key, without contacting the feed. The fetch prints the verified path. Omitting `--model` leaves installed packages alone.

```sh
python3 -m rankspool registry list --url "$URL" --public-key "$PUB" --offline
python3 -m rankspool registry fetch "$RELEASE" --url "$URL" --public-key "$PUB" --offline
```

Offline checks cannot detect withdrawals made after the last refresh. If signature or integrity checks fail, stop and confirm the feed and key fingerprint with the publisher.

## Upload another version or withdraw one

To accept uploads, start the same server with the publisher's **public** key. The private key stays on the signing machine. The next example assumes a separate package with a new version.

```sh
python3 -m rankspool registry serve --directory "$FEED" --allow-uploads-from "$KEY.pub"
```

Run the publishing commands in a second terminal with `KEY` and `URL` set as above.

```sh
python3 -m rankspool registry publish runs/calendar-v2 --url "$URL" \
  --signing-key "$KEY" --license LicenseRef-Private
python3 -m rankspool registry withdraw calendar@0.1.0 --url "$URL" --signing-key "$KEY"
```

A publisher can also use `--directory "$FEED"` in place of `--url "$URL"` for either operation. Each upload carries a signed index with exactly one change. The service verifies the new package against that index before exposing it. To correct a published version, withdraw it and issue a new one.

## Trust and limits

- The signature covers the license identifier, model fingerprint, manifest digest, version and withdrawal state. The manifest covers both adapter files. A trusted signature identifies the signing key. Evaluate adapter quality separately.
- The cache lives under `$RANKSPOOL_HOME/registry-cache` (default `~/.rankspool/registry-cache`) and separates each address and key. A refresh rejects a changed version, disappearance of an earlier entry or reversal of a known withdrawal. A first-time reader can still receive an older signed snapshot.
- Offline mode uses the most recently verified index. It cannot learn of later withdrawals. Refresh online before relying on current status. Withdrawal blocks new downloads through the server and updated clients. Existing local copies and active installations remain in place.
- The catalog, manifest and adapter config each have a 1 MiB limit. Weights have a 512 MiB limit. The server binds only to `127.0.0.1` and has no reader authentication. It is intended for local use. Remote hosting, access control and key rotation remain operator responsibilities.
- To test with temporary signing keys and synthetic adapters, run `python3 -m unittest discover -s tests -p 'test_registry*.py' -v`. Socket-pair tests exercise real HTTP requests when the host blocks TCP listeners.
