# memoize.plugin.zsh - memoize shell event emitter
# Activation: source /path/to/shell/memoize.plugin.zsh in ~/.zshrc
# Requires: zsh 5.1+, socat

# Guard: socat must be available for the plugin to function
if ! command -v socat >/dev/null 2>&1; then
    print -u2 "memoize: socat not found -- plugin disabled (install socat to enable event emission)"
    return 1
fi

# Load datetime module for millisecond-precision timestamps
zmodload zsh/datetime

# Session ID: unique per shell session (PID + epoch seconds)
# $$ = current shell PID; $EPOCHSECONDS = integer epoch seconds (no float)
_MEMOIZE_SESSION="${$}${EPOCHSECONDS}"

# Socket path: XDG_RUNTIME_DIR on systemd Linux, /tmp fallback on macOS
# Note: Phase 4 backend must use identical path resolution
_MEMOIZE_SOCK="${XDG_RUNTIME_DIR:-/tmp}/memoize.sock"

# Blocklist pattern built from ~/.memoize/blocklist at load time
# Format: "(pattern1|pattern2|...)" -- used with ${~var} glob matching
_memoize_blocklist_pattern=''

# _memoize_load_blocklist
# Reads ~/.memoize/blocklist and builds the glob alternation pattern.
# Silent no-op if the file does not exist.
_memoize_load_blocklist() {
    local f="${HOME}/.memoize/blocklist"
    _memoize_blocklist_pattern=''
    [[ ! -f $f ]] && return

    local line
    local -a parts
    while IFS= read -r line; do
        # Skip blank lines and comment lines
        [[ -z $line || $line == '#'* ]] && continue
        parts+=($line)
    done < "$f"

    # ${(j:|:)parts} joins array with | separator -- pure zsh built-in, no fork
    (( ${#parts} > 0 )) && _memoize_blocklist_pattern="(${(j:|:)parts})"
}

# Load blocklist at plugin source time
_memoize_load_blocklist

# _memoize_is_sensitive cmd
# Returns 0 (true/sensitive) if the command should be suppressed from socket stream.
# Returns 1 (false/clean) if safe to emit.
#
# Filter layers applied in order:
#   1. HISTORY_IGNORE (zsh variable -- NOT bash HISTIGNORE)
#   2. Built-in keyword patterns: *password*, *token*, *secret*, *bearer*
#   3. Secret value patterns: 32+ hex chars, JWT eyJ... shape, AKIA prefix
#   4. User blocklist glob patterns loaded from ~/.memoize/blocklist
_memoize_is_sensitive() {
    local cmd="$1"

    # Reload blocklist to pick up dynamic HOME changes (supports test isolation)
    _memoize_load_blocklist

    # Layer 1: Respect HISTORY_IGNORE (zsh variable name, NOT bash HISTIGNORE)
    if [[ -n $HISTORY_IGNORE && $cmd = ${~HISTORY_IGNORE} ]]; then
        return 0
    fi

    # Layer 2: Built-in keyword blocklist -- case uses native zsh glob patterns
    case $cmd in
        (*password*|*token*|*secret*|*bearer*) return 0 ;;
    esac

    # Layer 3: Secret value patterns -- =~ regex (built-in in zsh 5.1+, no module needed)
    # Long hex string: 32 or more consecutive hex characters
    [[ $cmd =~ '[0-9a-fA-F]{32,}' ]] && return 0
    # JWT-shaped token: three base64url segments starting with eyJ
    [[ $cmd =~ 'eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+' ]] && return 0
    # AWS access key ID prefix
    [[ $cmd =~ 'AKIA[0-9A-Z]{16}' ]] && return 0

    # Layer 4: User blocklist pattern (built at load time as alternation group)
    if [[ -n $_memoize_blocklist_pattern && $cmd = ${~_memoize_blocklist_pattern} ]]; then
        return 0
    fi

    return 1  # Not sensitive -- safe to emit
}

# _memoize_emit json
# Writes a newline-delimited JSON record to the Unix socket using fire-and-forget socat.
# - print -n: zsh built-in, no fork, no extra newline
# - -t 0.1: 100ms EOF-close timeout prevents socat process accumulation (SHELL-02)
# - 2>/dev/null: silent no-op when socket is absent (SHELL-04)
# - &!: zsh background+disown operator -- no job table entry, no SIGHUP, never delays prompt
# Respects $MEMOIZE_SOCK override (used by test suite) falling back to $_MEMOIZE_SOCK
_memoize_emit() {
    print -n -- "$1\n" | socat -t 0.1 - UNIX-CLIENT:"${MEMOIZE_SOCK:-$_MEMOIZE_SOCK}" 2>/dev/null &!
}

# State variables for preexec/precmd pairing
_memoize_cmd=''
_memoize_cwd=''
_memoize_start_sec=0
_memoize_start_ns=0

# _memoize_preexec cmd
# Hook: fires before each command execution.
# Records the command string, cwd, and start timestamp for use by _memoize_precmd.
# CRITICAL: No $() subshells -- all operations use zsh built-ins.
_memoize_preexec() {
    _memoize_cmd="$1"
    _memoize_cwd="$PWD"
    _memoize_start_sec=$epochtime[1]
    _memoize_start_ns=$epochtime[2]
}

# _memoize_precmd
# Hook: fires before each prompt display (after command completes).
# Emits a command event JSON to the socket if preexec recorded a command.
# CRITICAL: $? MUST be captured as the very first line -- any preceding code overwrites it.
# CRITICAL: No $() subshells -- all operations use zsh built-ins and parameter substitution.
_memoize_precmd() {
    local _exit_code=$?

    # Empty command guard: blank Enter means preexec did not fire -- emit nothing
    [[ -z $_memoize_cmd ]] && return

    # Compute duration and timestamp using integer epochtime array (no float precision loss)
    local duration_ms=$(( (epochtime[1] - _memoize_start_sec) * 1000 + (epochtime[2] - _memoize_start_ns) / 1000000 ))
    local timestamp_ms=$(( _memoize_start_sec * 1000 + _memoize_start_ns / 1000000 ))

    # Credential filter: drop sensitive commands entirely -- no redacted placeholders
    if _memoize_is_sensitive "$_memoize_cmd"; then
        _memoize_cmd=''
        return
    fi

    # JSON-escape the command string using zsh parameter substitution only -- no subshells
    # Order matters: backslash MUST be escaped first to avoid double-escaping
    local escaped="$_memoize_cmd"
    escaped=${escaped//\/\\}        # backslash -> double-backslash (FIRST)
    escaped=${escaped//\"/\\\"}        # double-quote -> backslash-double-quote
    escaped=${escaped//$'\n'/\n}      # literal newline -> \n
    escaped=${escaped//$'\t'/\t}      # literal tab -> \t (defensive)

    # Build and emit the command event JSON
    _memoize_emit "{\"type\":\"command\",\"session\":\"${_MEMOIZE_SESSION}\",\"command\":\"${escaped}\",\"cwd\":\"${_memoize_cwd}\",\"exit_code\":${_exit_code},\"duration_ms\":${duration_ms},\"timestamp\":${timestamp_ms}}"

    # Clear state to prevent double-emission if precmd fires without a new preexec
    _memoize_cmd=''
}

# _memoize_chpwd
# Hook: fires on every directory change (cd, pushd, popd, etc.).
# Emits a chpwd event with new cwd and previous cwd.
# CRITICAL: No $() subshells -- all operations use zsh built-ins.
_memoize_chpwd() {
    local prev="${OLDPWD:-}"
    local timestamp_ms=$(( epochtime[1] * 1000 + epochtime[2] / 1000000 ))

    _memoize_emit "{\"type\":\"chpwd\",\"session\":\"${_MEMOIZE_SESSION}\",\"cwd\":\"${PWD}\",\"prev_cwd\":\"${prev}\",\"timestamp\":${timestamp_ms}}"
}

# Register hooks using add-zsh-hook (additive -- safe with OMZ, Prezto, starship, etc.)
# Direct preexec()/precmd() definition would clobber other plugins' handlers.
autoload -Uz add-zsh-hook
add-zsh-hook preexec _memoize_preexec
add-zsh-hook precmd  _memoize_precmd
add-zsh-hook chpwd   _memoize_chpwd
