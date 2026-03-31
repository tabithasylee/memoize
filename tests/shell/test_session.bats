#!/usr/bin/env bats
load helpers/setup

setup() {
    start_socket_receiver
}

teardown() {
    stop_socket_receiver
}

@test "session ID is present in command event" {
    run zsh -c "
        source '$MEMOIZE_PLUGIN'
        MEMOIZE_SOCK='$MEMOIZE_SOCK'
        _memoize_preexec 'echo hello'
        _memoize_precmd
    "
    sleep 0.2
    output="$(read_socket_output)"
    [[ "$output" == *'"session":'* ]]
}

@test "session ID is present in chpwd event" {
    run zsh -c "
        source '$MEMOIZE_PLUGIN'
        MEMOIZE_SOCK='$MEMOIZE_SOCK'
        _memoize_chpwd
    "
    sleep 0.2
    output="$(read_socket_output)"
    [[ "$output" == *'"session":'* ]]
}

@test "session ID is non-empty string" {
    run zsh -c "
        source '$MEMOIZE_PLUGIN'
        MEMOIZE_SOCK='$MEMOIZE_SOCK'
        _memoize_preexec 'echo hello'
        _memoize_precmd
    "
    sleep 0.2
    output="$(read_socket_output)"
    # Extract session value — it should be a non-empty string (not empty quotes)
    [[ "$output" =~ '"session":"'([^\"]+)'"' ]]
    session_value="${BASH_REMATCH[1]}"
    [[ -n "$session_value" ]]
}
