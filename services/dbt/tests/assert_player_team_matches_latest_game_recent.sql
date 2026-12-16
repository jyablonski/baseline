-- The warning half of assert_player_team_matches_latest_game: a mismatch whose
-- player joined his latest team less than player_team_mismatch_grace_days ago.
-- That is usually a trade Basketball-Reference's roster pages have not caught
-- up with, so it warns rather than holding back gold and predictions; past the
-- grace period the same row fails the other test (docs/decisions/0016).
{{ config(severity='warn') }}

with mismatches as (
    {{ player_team_mismatches() }}
)

select * from mismatches
where mismatches.on_team_since > current_date - {{ var('player_team_mismatch_grace_days') }}
