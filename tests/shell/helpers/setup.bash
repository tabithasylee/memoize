# Shared test helper for memoize bats tests
# Load with: load helpers/setup
# This file is NOT a bats test file — no #!/usr/bin/env bats shebang

# Path to the plugin under test (resolved relative to this helper's location)
MEMOIZE_PLUGIN="$(cd "$BATS_TEST_DIRNAME/../.." && pwd)/shell/memoize.plugin.zsh"

# Temp socket path unique to this test run (uses PID to avoid collisions)
MEMOIZE_SOCK="$BATS_TMPDIR/memoize-test-$$.sock"

# File where the background receiver stores captured output
_RECEIVER_OUTPUT_FILE="$BATS_TMPDIR/receiver-output-$$.txt"

# PID of the background socat receiver (set by start_socket_receiver)
_RECEIVER_PID=""

# start_socket_receiver
#   Starts a socat UNIX-LISTEN receiver in the background.
#   Waits up to 1 second for the socket file to appear.
#   Captured output is stored in $_RECEIVER_OUTPUT_FILE.
start_socket_receiver() {
    # Clear any previous output
    > "$_RECEIVER_OUTPUT_FILE"

    socat UNIX-LISTEN:"$MEMOIZE_SOCK",fork - >> "$_RECEIVER_OUTPUT_FILE" 2>/dev/null &
    _RECEIVER_PID=$!

    # Wait up to 1 second for the socket file to appear
    local waited=0
    while [[ ! -S "$MEMOIZE_SOCK" ]] && (( waited < 10 )); do
        sleep 0.1
        (( waited++ ))
    done
}

# stop_socket_receiver
#   Kills the background socat receiver and removes the socket file.
#   Tolerates the receiver already being stopped.
stop_socket_receiver() {
    if [[ -n "$_RECEIVER_PID" ]]; then
        kill "$_RECEIVER_PID" 2>/dev/null || true
        wait "$_RECEIVER_PID" 2>/dev/null || true
        _RECEIVER_PID=""
    fi
    rm -f "$MEMOIZE_SOCK"
}

# read_socket_output
#   Prints whatever the receiver has captured so far.
#   Returns empty string if the output file doesn't exist.
read_socket_output() {
    if [[ -f "$_RECEIVER_OUTPUT_FILE" ]]; then
        cat "$_RECEIVER_OUTPUT_FILE"
    fi
}

# source_plugin [extra zsh code]
#   Runs zsh with the plugin sourced plus any additional code passed as arguments.
#   Sets MEMOIZE_SOCK to the test socket path.
#   Useful for invoking plugin hooks in isolated subshells.
source_plugin() {
    zsh -c "
        source '$MEMOIZE_PLUGIN'
        export MEMOIZE_SOCK='$MEMOIZE_SOCK'
        $*
    "
}
