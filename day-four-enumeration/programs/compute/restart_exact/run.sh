#!/usr/bin/env bash
# Launch the snapshot-818 exact counter from its extracted directory.
set -euo pipefail
here=$(cd -- "$(dirname -- "$0")" && pwd)
if [[ -f "$here/ideal_bag_dp.cpp" ]]; then
    here=$(cd "$here/../.." && pwd)
fi
cd "$here"

python_cmd="${PYTHON:-python3}"
work="${CAMPAIGN_DIR:-work}"
database="${DB:-$work/campaign.sqlite}"
bag="$work/ideal_bag_dp"
leaves="evidence/restart-20261130/leaves"
command="${1:-run}"
if (($#)); then shift; fi

build_bag() {
    local source=compute/restart_exact/ideal_bag_dp.cpp
    mkdir -p -- "$work"
    if [[ ! -x "$bag" || "$source" -nt "$bag" ]]; then
        local binary
        binary=$(mktemp "$work/.ideal-bag.XXXXXXXX")
        if ! "${CXX:-g++}" -O3 -march=native -std=c++17 "$source" -o "$binary"; then
            rm -f -- "$binary"
            return 1
        fi
        chmod +x "$binary"
        mv -f -- "$binary" "$bag"
    fi
}

case "$command" in
    check)
        exec "$python_cmd" -B -m compute.restart_exact.verify_total_formula
        ;;
    check-leaves)
        if (($# == 0)); then echo 'Usage: ./run.sh check-leaves FULL_ROOT.json.gz [options]' >&2; exit 2; fi
        build_bag
        exec "$python_cmd" -B -m compute.restart_exact.verify_leaf_totals "$@" --bag "$bag"
        ;;
    build)
        build_bag
        ;;
    status)
        q="${1:-all}"
        if (($#)); then shift; fi
        exec "$python_cmd" -B -m compute.restart_exact.solve_campaign "$q" --db "$database" --status "$@"
        ;;
    refine)
        build_bag
        q="${1:-all}"
        if (($#)); then shift; fi
        exec "$python_cmd" -B -m compute.restart_exact.refine_timeouts "$q" --db "$database" \
            --solver "$bag" --workers "${WORKERS:-32}" --seconds "${SECONDS_PER_LEAF:-180}" "$@"
        ;;
    import)
        build_bag
        qdir="${1:-$leaves}"
        if (($#)); then shift; fi
        if [[ ! -e "$qdir" ]]; then echo "No leaf certificates at $qdir" >&2; exit 2; fi
        exec "$python_cmd" -B -m compute.restart_exact.solve_campaign all --db "$database" \
            --solver "$bag" --import-leaves "$qdir" --max-leaves 0 "$@"
        ;;
    run|retry)
        build_bag
        q="${1:-all}"
        if (($#)); then shift; fi
        default_seconds=180
        if [[ $command == retry ]]; then default_seconds=900; fi
        bundle=()
        if [[ -d "$leaves" ]]; then bundle=(--bundled-leaves "$leaves"); fi
        exec "$python_cmd" -B -m compute.restart_exact.solve_campaign "$q" --db "$database" \
            --solver "$bag" --workers "${WORKERS:-32}" --seconds "${SECONDS_PER_LEAF:-$default_seconds}" \
            "${bundle[@]}" "$@"
        ;;
    *)
        echo 'Usage: ./run.sh {run|retry|refine|status} [all|Q] [options], or {check|check-leaves|import|build}' >&2
        exit 2
        ;;
esac
