"""AC6 (B9): audit/clean duplicate IntradayTick rows labeled dnse_ws.

Usage (inside core-api container after deploy, PYTHONPATH=/app/src):
  python /app/src/docs/evidence/dnse-ws-provenance-fix-1222/ac6_audit_dedup_1222.py --date 2026-12-22
  ... --apply   # coordinator B9 only, after deploy

Default is READ-ONLY audit; --apply deletes duplicates keeping min(id) per group.
Consumer cleanup (B9, read-only XINFO then XGROUP DELCONSUMER idle>3600000ms & pending=0):
  docker exec vninvest-core-redis redis-cli --raw -n 3 XINFO CONSUMERS vninvest:ticks:VNM dnse_ws_bridge
"""
import argparse
import os
import sys

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'vninvest_core.settings')
import django
django.setup()

from django.db.models import Count


def audit(date_str: str, source: str):
    from market_data.models import IntradayTick

    qs = IntradayTick.objects.filter(timestamp__date=date_str, source=source)
    dups = (qs.values('symbol', 'timestamp', 'price', 'volume', 'side', 'match_type')
            .annotate(c=Count('id')).filter(c__gt=1))
    groups = list(dups)
    print('date:', date_str, 'source:', source)
    print('total_labeled:', qs.count())
    print('duplicate_groups:', len(groups))
    print('extra_rows:', sum(g['c'] - 1 for g in groups))
    return qs, groups


def clean(qs, groups):
    from django.db.models import Min

    deleted = 0
    for g in groups:
        keep = qs.filter(**{k: v for k, v in g.items() if k != 'c'}).aggregate(
            min_id=Min('id'))['min_id']
        deleted += qs.filter(**{k: v for k, v in g.items() if k != 'c'}).exclude(
            id=keep).delete()[0]
    print('deleted_duplicate_rows:', deleted)
    return deleted


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--date', default='2026-12-22')
    parser.add_argument('--source', default='dnse_ws')
    parser.add_argument('--apply', action='store_true',
                        help='delete duplicate rows (coordinator B9 after deploy only)')
    args = parser.parse_args(argv)
    qs, groups = audit(args.date, args.source)
    if args.apply and groups:
        clean(qs, groups)


if __name__ == '__main__':
    main(sys.argv[1:])
