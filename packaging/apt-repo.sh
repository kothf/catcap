#!/usr/bin/env bash
# Create and update a signed APT repository for any number of .deb packages,
# published as static files from a GitHub repository with GitHub Pages.
#
#   packaging/apt-repo.sh add dist/catcap_0.2.6_all.deb [more.deb ...]
#   packaging/apt-repo.sh remove <package-name>
#   packaging/apt-repo.sh list
#   packaging/apt-repo.sh client          # print install commands for users
#   packaging/apt-repo.sh backup-key      # export the signing key for safekeeping
#
# Options for add/remove: --no-push (commit locally only).
#
# Settings (environment variables, or put them in ~/.config/apt-repo.conf):
#   APT_REPO_GIT     git URL of the repository that holds the published files
#                    (default https://github.com/kothf/apt.git)
#   APT_REPO_BRANCH  branch GitHub Pages serves (default main)
#   APT_REPO_URL     public URL of the repository (default https://kothf.github.io/apt)
#   APT_REPO_NAME    short name used for the keyring and sources file (default kothf)
#   APT_REPO_LABEL   human-readable label (default "kothf apps")
#   APT_REPO_CODENAME, APT_REPO_COMPONENTS, APT_REPO_ARCHS
#                    (defaults: stable, main, "amd64 arm64 i386"; Architecture: all
#                    packages are listed for every architecture automatically)
#   APT_REPO_KEY     fingerprint of an existing GPG key to sign with; if unset,
#                    a key named "$APT_REPO_LABEL signing key" is found or created
#   APT_REPO_WORKDIR local clone of APT_REPO_GIT (default ~/.cache/apt-repo/<name>)
#
# Needs: reprepro, gnupg, git, dpkg-dev  (sudo apt install reprepro gnupg git dpkg-dev)
set -euo pipefail

CONF="${XDG_CONFIG_HOME:-$HOME/.config}/apt-repo.conf"
# shellcheck disable=SC1090
[ -f "$CONF" ] && . "$CONF"

APT_REPO_GIT="${APT_REPO_GIT:-https://github.com/kothf/apt.git}"
APT_REPO_BRANCH="${APT_REPO_BRANCH:-main}"
APT_REPO_URL="${APT_REPO_URL:-https://kothf.github.io/apt}"
APT_REPO_NAME="${APT_REPO_NAME:-kothf}"
APT_REPO_LABEL="${APT_REPO_LABEL:-kothf apps}"
APT_REPO_CODENAME="${APT_REPO_CODENAME:-stable}"
APT_REPO_COMPONENTS="${APT_REPO_COMPONENTS:-main}"
APT_REPO_ARCHS="${APT_REPO_ARCHS:-amd64 arm64 i386}"
APT_REPO_WORKDIR="${APT_REPO_WORKDIR:-${XDG_CACHE_HOME:-$HOME/.cache}/apt-repo/$APT_REPO_NAME}"
KEY_UID="${APT_REPO_LABEL} signing key"
COMPONENT="${APT_REPO_COMPONENTS%% *}"   # packages go into the first component

die() { echo "apt-repo: $*" >&2; exit 1; }
info() { echo "==> $*"; }

need_tools() {
    local missing=()
    for t in reprepro gpg git dpkg-deb; do
        command -v "$t" >/dev/null 2>&1 || missing+=("$t")
    done
    [ ${#missing[@]} -eq 0 ] || die "missing: ${missing[*]}. Install with: sudo apt install reprepro gnupg git dpkg-dev"
}

# Print the fingerprint of the signing key, creating the key on first use.
signing_key() {
    if [ -n "${APT_REPO_KEY:-}" ]; then
        gpg --list-secret-keys "$APT_REPO_KEY" >/dev/null 2>&1 || die "no secret key $APT_REPO_KEY in your keyring"
        echo "$APT_REPO_KEY"; return
    fi
    local fpr
    fpr="$(gpg --list-secret-keys --with-colons "=$KEY_UID" 2>/dev/null | awk -F: '/^fpr:/ {print $10; exit}')"
    if [ -z "$fpr" ]; then
        info "Creating GPG signing key \"$KEY_UID\" (gpg will ask for a passphrase)" >&2
        gpg --quiet --quick-generate-key "$KEY_UID" rsa4096 sign never >&2
        fpr="$(gpg --list-secret-keys --with-colons "=$KEY_UID" | awk -F: '/^fpr:/ {print $10; exit}')"
        [ -n "$fpr" ] || die "key creation failed"
        echo "    Back it up with: $0 backup-key" >&2
    fi
    echo "$fpr"
}

# Clone or update the local copy of the published repository.
checkout() {
    if [ -d "$APT_REPO_WORKDIR/.git" ]; then
        git -C "$APT_REPO_WORKDIR" fetch -q origin || die "cannot fetch $APT_REPO_GIT"
        if git -C "$APT_REPO_WORKDIR" rev-parse -q --verify "origin/$APT_REPO_BRANCH" >/dev/null; then
            git -C "$APT_REPO_WORKDIR" checkout -q -B "$APT_REPO_BRANCH" "origin/$APT_REPO_BRANCH"
            git -C "$APT_REPO_WORKDIR" reset -q --hard "origin/$APT_REPO_BRANCH"
        fi
    else
        info "Cloning $APT_REPO_GIT into $APT_REPO_WORKDIR"
        mkdir -p "$(dirname "$APT_REPO_WORKDIR")"
        git clone -q "$APT_REPO_GIT" "$APT_REPO_WORKDIR" 2>/dev/null \
            || die "cannot clone $APT_REPO_GIT. Create the repository on GitHub first (public, can be empty)."
        if git -C "$APT_REPO_WORKDIR" rev-parse -q --verify "origin/$APT_REPO_BRANCH" >/dev/null; then
            git -C "$APT_REPO_WORKDIR" checkout -q -B "$APT_REPO_BRANCH" "origin/$APT_REPO_BRANCH"
        else
            git -C "$APT_REPO_WORKDIR" checkout -q --orphan "$APT_REPO_BRANCH"
        fi
    fi
}

deb_field() { dpkg-deb -f "$1" "$2"; }

# Keep only the newest version of each package/architecture from the given .deb files.
newest_debs() {
    declare -A best=()
    local f key
    for f in "$@"; do
        key="$(deb_field "$f" Package)|$(deb_field "$f" Architecture)"
        if [ -z "${best[$key]:-}" ] || dpkg --compare-versions \
            "$(deb_field "$f" Version)" gt "$(deb_field "${best[$key]}" Version)"; then
            best[$key]="$f"
        fi
    done
    for key in "${!best[@]}"; do printf '%s\n' "${best[$key]}"; done
}

client_commands() {
    cat <<EOF
sudo install -d -m 0755 /etc/apt/keyrings
wget -qO- $APT_REPO_URL/$APT_REPO_NAME.gpg | sudo tee /etc/apt/keyrings/$APT_REPO_NAME.gpg >/dev/null
echo "deb [signed-by=/etc/apt/keyrings/$APT_REPO_NAME.gpg] $APT_REPO_URL $APT_REPO_CODENAME $APT_REPO_COMPONENTS" | sudo tee /etc/apt/sources.list.d/$APT_REPO_NAME.list
sudo apt update
EOF
}

write_site_files() {
    local dir="$1" fpr="$2" list
    gpg --export "$fpr" > "$dir/$APT_REPO_NAME.gpg"
    gpg --armor --export "$fpr" > "$dir/$APT_REPO_NAME.asc"
    touch "$dir/.nojekyll"
    { echo '#!/bin/sh'; echo '# Adds this APT repository to the system.'; echo 'set -e'; client_commands; } > "$dir/install.sh"
    list="$(find "$dir/pool" -name '*.deb' -printf '%f\n' 2>/dev/null | sort)"
    cat > "$dir/README.md" <<EOF
# $APT_REPO_LABEL

APT repository, signed with key \`$fpr\`.

## Add it (Debian, Ubuntu, Linux Mint)

\`\`\`bash
$(client_commands)
\`\`\`

Or in one line: \`wget -qO- $APT_REPO_URL/install.sh | sh\`

Then install a package, for example \`sudo apt install catcap\`.

## Packages

$(printf '%s\n' "$list" | sed '/^$/d; s/^/- /')
EOF
    {
        echo "<!doctype html><meta charset=utf-8><title>$APT_REPO_LABEL</title>"
        echo "<h1>$APT_REPO_LABEL</h1><p>APT repository. Add it with:</p><pre>"
        client_commands | sed 's/&/\&amp;/g; s/</\&lt;/g; s/>/\&gt;/g'
        echo "</pre><h2>Packages</h2><ul>"
        printf '%s\n' "$list" | sed '/^$/d; s|.*|<li>&</li>|'
        echo "</ul>"
    } > "$dir/index.html"
}

# Rebuild dists/ and pool/ from the packages already published plus extra .deb files,
# minus any package named in DROP. The published pool is the source of truth, so this
# works from any computer that has the signing key.
rebuild() {
    local fpr="$1"; shift
    local tmp; tmp="$(mktemp -d)"
    # shellcheck disable=SC2064
    trap "rm -rf '$tmp'" EXIT

    mkdir -p "$tmp/conf"
    cat > "$tmp/conf/distributions" <<EOF
Origin: $APT_REPO_LABEL
Label: $APT_REPO_LABEL
Codename: $APT_REPO_CODENAME
Suite: $APT_REPO_CODENAME
Architectures: $APT_REPO_ARCHS
Components: $APT_REPO_COMPONENTS
Description: $APT_REPO_LABEL
SignWith: $fpr
EOF

    local inputs=() f
    while IFS= read -r -d '' f; do inputs+=("$f"); done \
        < <(find "$APT_REPO_WORKDIR/pool" -name '*.deb' -print0 2>/dev/null)
    inputs+=("$@")
    local selected=()
    if [ ${#inputs[@]} -gt 0 ]; then
        while IFS= read -r f; do
            [[ " ${DROP:-} " == *" $(deb_field "$f" Package) "* ]] && continue
            selected+=("$f")
        done < <(newest_debs "${inputs[@]}")
    fi

    local opts
    for f in "${selected[@]}"; do
        opts=()   # reprepro refuses packages without Section/Priority; give them defaults
        [ -n "$(deb_field "$f" Section)" ] || opts+=(-S misc)
        [ -n "$(deb_field "$f" Priority)" ] || opts+=(-P optional)
        reprepro -b "$tmp" --silent -C "$COMPONENT" "${opts[@]}" includedeb "$APT_REPO_CODENAME" "$f" \
            || die "reprepro could not add $(basename "$f")"
    done
    reprepro -b "$tmp" --silent export "$APT_REPO_CODENAME"

    rm -rf "$APT_REPO_WORKDIR/dists" "$APT_REPO_WORKDIR/pool"
    cp -r "$tmp/dists" "$APT_REPO_WORKDIR/"
    [ -d "$tmp/pool" ] && cp -r "$tmp/pool" "$APT_REPO_WORKDIR/"
    write_site_files "$APT_REPO_WORKDIR" "$fpr"
    rm -rf "$tmp"; trap - EXIT
}

commit_and_push() {
    local msg="$1" push="$2"
    git -C "$APT_REPO_WORKDIR" add -A
    if git -C "$APT_REPO_WORKDIR" diff --cached --quiet; then
        info "Nothing changed"; return
    fi
    git -C "$APT_REPO_WORKDIR" commit -q -m "$msg"
    if [ "$push" = 1 ]; then
        info "Publishing to $APT_REPO_GIT ($APT_REPO_BRANCH)"
        git -C "$APT_REPO_WORKDIR" push -q origin "HEAD:$APT_REPO_BRANCH"
        info "Done. Live at $APT_REPO_URL within a minute or two."
    else
        info "Committed in $APT_REPO_WORKDIR (not pushed)"
    fi
}

cmd="${1:-}"; [ $# -gt 0 ] && shift
push=1; args=()
for a in "$@"; do
    case "$a" in
        --no-push) push=0 ;;
        *) args+=("$a") ;;
    esac
done
set -- "${args[@]+"${args[@]}"}"

case "$cmd" in
    add)
        [ $# -gt 0 ] || die "usage: $0 add FILE.deb [FILE.deb ...]"
        need_tools
        debs=()
        for f in "$@"; do
            [ -f "$f" ] || die "no such file: $f"
            dpkg-deb -f "$f" Package >/dev/null 2>&1 || die "not a .deb package: $f"
            debs+=("$(realpath "$f")")
        done
        fpr="$(signing_key)"
        checkout
        fresh=()
        for f in "${debs[@]}"; do
            pkg="$(deb_field "$f" Package)"; arch="$(deb_field "$f" Architecture)"; ver="$(deb_field "$f" Version)"
            old=""
            for p in "$APT_REPO_WORKDIR"/pool/*/*/"$pkg"/"${pkg}"_*_"$arch".deb; do
                [ -f "$p" ] && [ "$(deb_field "$p" Package)" = "$pkg" ] && old="$(deb_field "$p" Version)"
            done
            if [ -n "$old" ] && ! dpkg --compare-versions "$ver" gt "$old"; then
                echo "skip: $(basename "$f") ($pkg $old is already published; bump the version)"
            else
                fresh+=("$f")
            fi
        done
        [ ${#fresh[@]} -gt 0 ] || { info "Nothing new to publish"; exit 0; }
        debs=("${fresh[@]}")
        rebuild "$fpr" "${debs[@]}"
        names="$(for f in "${debs[@]}"; do basename "$f"; done | paste -sd' ')"
        commit_and_push "Add $names" "$push"
        echo; echo "Users add the repository with:"; client_commands
        ;;
    remove)
        [ $# -gt 0 ] || die "usage: $0 remove PACKAGE [PACKAGE ...]"
        need_tools
        fpr="$(signing_key)"
        checkout
        DROP="$*" rebuild "$fpr"
        commit_and_push "Remove $*" "$push"
        ;;
    list)
        need_tools
        checkout
        find "$APT_REPO_WORKDIR/pool" -name '*.deb' -printf '%f\n' 2>/dev/null | sort
        ;;
    client)
        client_commands
        ;;
    backup-key)
        fpr="$(signing_key)"
        out="$HOME/$APT_REPO_NAME-signing-key.asc"
        gpg --armor --export-secret-keys "$fpr" > "$out"
        chmod 600 "$out"
        echo "Secret key saved to $out. Move it to a safe private place (a USB stick or password manager), never into git."
        echo "Restore on another computer with: gpg --import $out"
        ;;
    *)
        sed -n '2,28p' "$0" | sed 's/^# \{0,1\}//'
        [ -z "$cmd" ] || [ "$cmd" = help ] || [ "$cmd" = -h ] || [ "$cmd" = --help ] || exit 1
        ;;
esac
