#!/bin/bash
# Clipboard history picker (cliphist + rofi) with image thumbnails.
# Usage: rofi-cliphist.sh [c|d|w]
#   c  Copy selected entry (default)
#   d  Delete selected entry
#   w  Wipe all history (asks first)
#   s  Store stdin in history (run by "wl-paste --watch"); makes the thumbnail
#      and records the copy time of images
# Image entries older than MAX_AGE_DAYS are removed. Text entries are kept.
set -euo pipefail

MODE="${1:-c}"
ICON_ARGS=()
THUMBS="${XDG_CACHE_HOME:-$HOME/.cache}/cliphist-thumbs"
THEME="$HOME/.config/rofi/clipboard.rasi"
TEXTS="${XDG_CACHE_HOME:-$HOME/.cache}/cliphist-texts"   # full text of entries cliphist cut at 100 chars
SEEN="$THUMBS/.seen"   # "<id> <epoch>" for each image entry
MAX_AGE_DAYS=7
IMG_RE=$'^[0-9]+\t(\\[\\[ )?binary data '
mkdir -p "$THUMBS" "$TEXTS"
touch "$SEEN"

make_thumb() {   # make_thumb <id> <list line>
    local thumb="$THUMBS/$1.png"
    [ -s "$thumb" ] || printf '%s' "$2" | cliphist decode \
        | convert - -thumbnail '160x160>' -strip -define png:compression-level=1 "png:$thumb" 2>/dev/null \
        || rm -f "$thumb"
}

# Delete image entries older than MAX_AGE_DAYS. Needs $list. Sets $list again if it deleted any.
prune_old_images() {
    local now expired
    now="$(date +%s)"
    expired="$(awk -F'\t' -v now="$now" -v cutoff="$((now - MAX_AGE_DAYS * 86400))" -v seen="$SEEN" '
        BEGIN { while ((getline l < seen) > 0) { split(l, a, " "); ts[a[1]] = a[2] } }
        $0 ~ /^[0-9]+\t(\[\[ )?binary data / {
            if (!($1 in ts)) print $1, now >> seen
            else if (ts[$1] < cutoff) print
        }' <<< "$list" 2>/dev/null)"
    if [ -n "$expired" ]; then
        cliphist delete <<< "$expired"
        list="$(cliphist list)"
    fi
}

if [ "$MODE" = s ]; then
    cliphist store
    list="$(cliphist list | head -n 200)"
    first="$(head -n1 <<< "$list")"
    if [[ "$first" =~ $IMG_RE ]]; then
        id="${first%%$'\t'*}"
        echo "$id $(date +%s)" >> "$SEEN"
        make_thumb "$id" "$first"
    fi
    list="$(cliphist list)"
    prune_old_images
    exit 0
fi

rofi_menu() {
    rofi -dmenu -i -show-icons -theme "$THEME" "$@"
}

if [ "$MODE" = w ]; then
    answer="$(printf 'Yes\nNo\n' | rofi_menu -p 'Wipe history?' -no-custom -theme-str 'listview { lines: 2; }')"
    if [ "$answer" = Yes ]; then
        cliphist wipe
        rm -f "$THUMBS"/* "$TEXTS"/*
        : > "$SEEN"
    fi
    exit 0
fi

list="$(cliphist list)"
[ -n "$list" ] || { notify-send -a cliphist "Clipboard history is empty" 2>/dev/null || true; exit 0; }

prune_old_images

# Thumbnails: only missing ones are decoded, in parallel (normally already made by the store hook).
export -f make_thumb; export THUMBS
image_lines="$(grep -E "$IMG_RE" <<< "$list" || true)"
while IFS=$'\t' read -r id text; do
    if [ -n "$id" ] && [ ! -s "$THUMBS/$id.png" ]; then
        printf '%s\0%s\0' "$id" "$id"$'\t'"$text"
    fi
done <<< "$image_lines" | xargs -0 -r -n2 -P8 bash -c 'make_thumb "$1" "$2"' _

# Drop thumbnails of entries that no longer exist.
comm -13 <(cut -f1 <<< "$image_lines" | sed 's/$/.png/' | sort) <(ls "$THUMBS" | sort) | sed "s#^#$THUMBS/#" | xargs -r rm -f
# Forget copy times of entries that no longer exist.
awk -F'[ \t]' 'NR == FNR { k[$1]; next } $1 in k' <(cut -f1 <<< "$image_lines") "$SEEN" > "$SEEN.new" && mv "$SEEN.new" "$SEEN"

# cliphist cuts previews at 100 chars. Fetch (and cache) the full text of those entries
# so "…" only shows when the text really overflows 2 lines.
long_ids="$(awk -F'\t' 'length($2) >= 99 && $2 !~ /^(\[\[ )?binary data /' <<< "$list" 2>/dev/null | cut -f1)"
export TEXTS
while read -r id; do
    [ -n "$id" ] && [ ! -s "$TEXTS/$id" ] && printf '%s\0' "$id"
done <<< "$long_ids" | xargs -0 -r -n1 -P8 bash -c 'printf "%s\t" "$1" | cliphist decode | head -c 400 | tr -s "[:space:]" " " > "$TEXTS/$1"' _ || true
comm -13 <(sort <<< "$long_ids") <(ls "$TEXTS" | sort) | sed "s#^#$TEXTS/#" | xargs -r rm -f

# Build rofi rows in one awk pass (bash strings cannot hold NUL).
# Records end with \x1e. Image rows get a thumbnail icon; text rows wrap at 84 chars, max 2 lines (… only if the text is longer).
rows_file="$(mktemp)"
trap 'rm -f "$rows_file"' EXIT
awk -F'\t' -v thumbs="$THUMBS" -v texts="$TEXTS" '
function wrap(t,   out, n, cut) {
    n = 0
    while (length(t) > 84 && n < 1) {
        cut = 84
        while (cut > 1 && substr(t, cut + 1, 1) != " ") cut--
        if (cut == 1) cut = 84
        out = out substr(t, 1, cut) "\n"
        t = substr(t, cut + 1); sub(/^ +/, "", t)
        n++
    }
    return out (length(t) > 84 ? substr(t, 1, 83) "…" : t)
}
/^[0-9]+\t(\[\[ )?binary data / {
    label = $2; sub(/^(\[\[ )?binary data /, "", label); sub(/ \]\]$/, "", label)
    printf "%s%c%s%s%s%s", label, 0, "icon", "\037", thumbs "/" $1 ".png", "\036"
    next
}
{
    t = $2
    if (length(t) >= 99 && (getline full < (texts "/" $1)) > 0) t = full
    close(texts "/" $1)
    printf "%s\036", wrap(substr(t, 1, 400))
}
' <<< "$list" > "$rows_file" 2>/dev/null

# Reserve thumbnail space only when the list has images.
[ -n "$image_lines" ] || ICON_ARGS=(-theme-str 'element-icon { size: 0; }')

case "$MODE" in
    c) prompt="Copy" ;;
    d) prompt="Delete" ;;
    *) echo "Usage: $0 [c|d|w]" >&2; exit 1 ;;
esac

idx="$(rofi_menu "${ICON_ARGS[@]}" -sep $'\x1e' -p "$prompt" -format i < "$rows_file")" || exit 0
[ -n "$idx" ] || exit 0
line="$(sed -n "$((idx + 1))p" <<< "$list")"

case "$MODE" in
    c) printf '%s' "$line" | cliphist decode | wl-copy ;;
    d) printf '%s' "$line" | cliphist delete ;;
esac
