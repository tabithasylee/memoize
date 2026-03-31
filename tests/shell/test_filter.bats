#!/usr/bin/env bats
load helpers/setup

setup() {
    start_socket_receiver
}

teardown() {
    stop_socket_receiver
}

# Helper: run a command through the plugin and assert no socket output
_assert_filtered() {
    local cmd="$1"
    local extra="${2:-}"
    run zsh -c "
        source '$MEMOIZE_PLUGIN'
        MEMOIZE_SOCK='$MEMOIZE_SOCK'
        ${extra}
        _memoize_preexec '${cmd}'
        _memoize_precmd
    "
    sleep 0.2
    output="$(read_socket_output)"
    [[ -z "$output" ]]
}

@test "command containing 'password' produces no socket output" {
    _assert_filtered "export password=x"
}

@test "command containing 'token' produces no socket output" {
    _assert_filtered "echo mytoken"
}

@test "command containing 'secret' produces no socket output" {
    _assert_filtered "echo mysecret"
}

@test "command containing 'bearer' produces no socket output" {
    _assert_filtered "curl -H 'Authorization: bearer abc123'"
}

@test "command containing JWT-shaped value produces no socket output" {
    _assert_filtered "echo eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJ4In0.abc"
}

@test "command containing 32-char hex string produces no socket output" {
    _assert_filtered "echo abcdef1234567890abcdef1234567890"
}

@test "command containing AKIA prefix produces no socket output" {
    _assert_filtered "echo AKIA1234567890123456"
}

@test "HISTORY_IGNORE pattern suppresses socket output" {
    run zsh -c "
        source '$MEMOIZE_PLUGIN'
        MEMOIZE_SOCK='$MEMOIZE_SOCK'
        HISTORY_IGNORE='*git*'
        _memoize_preexec 'git status'
        _memoize_precmd
    "
    sleep 0.2
    output="$(read_socket_output)"
    [[ -z "$output" ]]
}

@test "user blocklist file pattern suppresses socket output" {
    # Isolate from real user HOME by pointing HOME to BATS_TMPDIR
    run zsh -c "
        source '$MEMOIZE_PLUGIN'
        MEMOIZE_SOCK='$MEMOIZE_SOCK'
        export HOME='$BATS_TMPDIR'
        mkdir -p '$BATS_TMPDIR/.memoize'
        echo 'deploy*' > '$BATS_TMPDIR/.memoize/blocklist'
        _memoize_preexec 'deploy prod'
        _memoize_precmd
    "
    sleep 0.2
    output="$(read_socket_output)"
    [[ -z "$output" ]]
}
