set -euo pipefail

usage() {
  printf 'Usage: %s apply powersave|balanced|performance\n' "$0" >&2
  printf '       %s sdr-temporary -- command [args...]\n' "$0" >&2
}

hypr_eval() {
  local reply status=0
  reply="$(hyprctl eval "$1")" || status=$?
  if (( status != 0 )) || [[ "$reply" != "ok" ]]; then
    printf 'Hyprland eval failed: %s\n' "$reply" >&2
    return "$((status == 0 ? 1 : status))"
  fi
  printf '%s\n' "$reply"
}

apply_profile() {
  local primary_refresh secondary_refresh vrr bitdepth=8 cm=srgb brightness=1
  case "$1" in
    powersave)
      primary_refresh=120.00 secondary_refresh=120.00 vrr=0
      ;;
    balanced)
      primary_refresh=200.00 secondary_refresh=143.97 vrr=2
      ;;
    performance)
      primary_refresh=200.00 secondary_refresh=143.97 vrr=2 bitdepth=10 cm=hdr brightness=1.2
      ;;
    *)
      printf 'Unknown Hyprland display profile: %s\n' "$1" >&2
      exit 2
      ;;
  esac

  hypr_eval "
    hl.config({ misc = { vrr = $vrr } })
    hl.monitor({ output = 'DP-1', mode = '2560x1440@$primary_refresh', position = '0x0',
                 scale = '1', vrr = $vrr, cm = '$cm', bitdepth = $bitdepth, sdrbrightness = $brightness })
    hl.monitor({ output = 'DP-3', mode = '2560x1440@$secondary_refresh', position = 'auto-right',
                 scale = '1', vrr = $vrr, cm = '$cm', bitdepth = $bitdepth, sdrbrightness = $brightness })
  "
}

screenshot_rules() {
  # Tracked HDR outputs have exact rules. hl.monitor merges these fields into their existing calibration.
  jq -er --arg cm "$1" '
    if type != "array" then error("Expected a monitor array") else . end
    | map(select(.colorManagementPreset == "hdr")
      # Use code points so names cannot be interpreted as Lua or hyprctl syntax.
      | (.name | if length > 0 and index("\u0000") == null then explode | join(",")
                 else error("Invalid monitor name") end) as $output
      | (if $cm == "hdr" and (.currentFormat | test("2101010")) then 10 else 8 end) as $bitdepth
      | "hl.monitor({ output = utf8.char(\($output)), cm = \($cm | @json), bitdepth = \($bitdepth) })")
    | join("\n")
  '
}

restore() {
  local status="$1" restore_status=0
  trap '' INT TERM
  hypr_eval "$2" >/dev/null || restore_status=$?
  exit "$((status != 0 ? status : restore_status))"
}

sdr_temporary() {
  if [[ "${1:-}" != "--" ]]; then
    usage
    exit 2
  fi
  shift

  if [[ $# -eq 0 ]]; then
    usage
    exit 2
  fi

  local monitors_json sdr_lua
  monitors_json="$(hyprctl monitors -j)"
  sdr_lua="$(screenshot_rules srgb <<<"$monitors_json")"
  if [[ -n "$sdr_lua" ]]; then
    restore_lua="$(screenshot_rules hdr <<<"$monitors_json")"
    trap 'restore "$?" "$restore_lua"' EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM
    hypr_eval "$sdr_lua" >/dev/null
    sleep 0.2
  fi

  "$@"
}

case "${1:-}" in
  apply)
    if [[ $# -ne 2 ]]; then
      usage
      exit 2
    fi
    shift
    apply_profile "$1"
    ;;
  sdr-temporary)
    shift
    sdr_temporary "$@"
    ;;
  *)
    usage
    exit 2
    ;;
esac
