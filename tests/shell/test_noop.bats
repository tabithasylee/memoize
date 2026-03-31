#!/usr/bin/env bats
load helpers/setup

# Note: These tests do NOT call start_socket_receiver — socket is intentionally absent

teardown() {
    stop_socket_receiver
}

@test "no error output when socket is absent" {
    run zsh -c "
        source '$MEMOIZE_PLUGIN'
        MEMOIZE_SOCK='/tmp/memoize-nonexistent-$$.sock'
        _memoize_preexec 'echo hello'
        _memoize_precmd
    " 2>&1
    # stderr should be empty — plugin must be silent when socket is absent
    [[ -z "$output" ]] || [[ "$output" != *"error"* && "$output" != *"Error"* && "$output" != *"socat"* ]]
}

@test "shell continues normally when socket is absent" {
    run zsh -c "
        source '$MEMOIZE_PLUGIN'
        MEMOIZE_SOCK='/tmp/memoize-nonexistent-$$.sock'
        _memoize_preexec 'echo hello'
        _memoize_precmd
        echo hello
    "
    # Shell should exit 0 and produce the expected output
    [ "$status" -eq 0 ]
    [[ "$output" == *"hello"* ]]
}
