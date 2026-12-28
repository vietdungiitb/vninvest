# PRICE-SCALE-FIX-1227 data repair (OPS-3..6, plan v2 section 4.2).
# Run inside staging container: docker exec -i -w /app/src vninvest-core-api python manage.py shell --no-startup < this file
# Env: PRICE_REPAIR_MODE = backup|dry|ticks|bars|facts|verify (default dry)
#      PRICE_REPAIR_DATES = comma list yyyy-mm-dd ICT (default 2026-12-21..25,2026-12-28)
import os
from datetime import datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

MODE = os.environ.get('PRICE_REPAIR_MODE', 'dry')
DATES = [d.strip() for d in os.environ.get(
    'PRICE_REPAIR_DATES', '2026-12-21,2026-12-22,2026-12-23,2026-12-24,2026-12-25,2026-12-28').split(',') if d.strip()]
ICT = ZoneInfo('Asia/Ho_Chi_Minh')

from django.db import connection, transaction
from market_data.models import IntradayTick, IntradayBar
from market_data.pricing import normalize_thousand_vnd_price, resolve_ref_close_for_symbol_date
from market_data.tick_dedup import assign_rest_dedup_keys

print(f'REPAIR_MODE={MODE} dates={DATES}', flush=True)
cur = connection.cursor()
cur.execute("SET max_parallel_workers_per_gather=0")
cur.execute("SET work_mem='64MB'")


def day_bounds(date_str):
    d = datetime.strptime(date_str, '%Y-%m-%d').date()
    start = datetime.combine(d, time.min, tzinfo=ICT)
    return d, start, start + timedelta(days=1)


def candidate_symbols(date_str):
    d, start, end = day_bounds(date_str)
    cur.execute(
        "SET LOCAL work_mem='8MB'")
    rows = IntradayTick.objects.filter(timestamp__gte=start, timestamp__lt=end, price__gt=0, price__lt=1000) \
        .values_list('symbol', flat=True).distinct().order_by('symbol')
    out = []
    for sym in rows:
        ref = resolve_ref_close_for_symbol_date(sym, d)
        if ref is not None and ref >= 5000:
            out.append(sym)
    return out, ref


def scaled(price, ref):
    new_price, changed = normalize_thousand_vnd_price(price, ref)
    return (Decimal(str(new_price)) if changed else price), changed


if MODE == 'backup':
    stmts = [
        ("tick_bak", "CREATE TABLE IF NOT EXISTS market_data_intradaytick_bak_20261228 AS SELECT * FROM market_data_intraday_tick WHERE timestamp >= '2026-12-21+07'"),
        ("bar_bak", "CREATE TABLE IF NOT EXISTS market_data_intraday_bar_bak_20261228 AS SELECT * FROM market_data_intraday_bar WHERE datetime >= '2026-12-21+07'"),
        ("facts_bak", "CREATE TABLE IF NOT EXISTS market_serving_sessionfactsbucket_bak_20261228 AS SELECT * FROM market_serving_sessionfactsbucket WHERE session_date >= '2026-12-21'"),
        ("whale_bak", "CREATE TABLE IF NOT EXISTS signal_intelligence_whalealertcanonical_bak_20261228 AS SELECT * FROM signal_intelligence_whalealertcanonical WHERE session_date >= '2026-12-21'"),
    ]
    for name, sql in stmts:
        cur.execute(sql)
        cur.execute(f"SELECT COUNT(*) FROM {sql.split('AS SELECT * FROM ')[1].split(' ')[0]}_bak_20261228") if False else None
    for tbl in ['market_data_intradaytick_bak_20261228', 'market_data_intraday_bar_bak_20261228',
                'market_serving_sessionfactsbucket_bak_20261228', 'signal_intelligence_whalealertcanonical_bak_20261228']:
        cur.execute(f"SELECT COUNT(*) FROM {tbl}")
        print('BACKUP', tbl, cur.fetchone()[0], flush=True)
    print('BACKUP_DONE', flush=True)

elif MODE in ('dry', 'ticks'):
    apply = MODE == 'ticks'
    total_cand = total_del = total_rekey = 0
    for date_str in DATES:
        d, start, end = day_bounds(date_str)
        syms, _ = candidate_symbols(date_str)
        print(f'DATE {date_str} candidate_symbols={len(syms)}', flush=True)
        for sym in syms:
            ref = resolve_ref_close_for_symbol_date(sym, d)
            rows = list(IntradayTick.objects.filter(symbol=sym, timestamp__gte=start, timestamp__lt=end).order_by('id'))
            cand = {}
            for r in rows:
                np_, changed = scaled(r.price, ref)
                if changed:
                    cand[r.id] = np_
            if not cand:
                continue
            from collections import Counter
            by_src = Counter(r.source for r in rows if r.id in cand)
            rest_rows = [r for r in rows if str(r.dedup_key or '').startswith('rest:')]
            dicts = []
            for r in rest_rows:
                dicts.append({
                    'id': r.id, 'symbol': r.symbol, 'timestamp': r.timestamp,
                    'price': cand.get(r.id, r.price), 'volume': r.volume,
                    'side': r.side, 'match_type': r.match_type, 'source': r.source,
                })
            keyed = assign_rest_dedup_keys(dicts) if dicts else []
            new_key_by_id = {x['id']: x['dedup_key'] for x in keyed}
            # collision simulation: new key vs keys of rows outside rest rekey set (same symbol-date)
            existing_keys = {}
            for r in rows:
                if r.id not in new_key_by_id and r.dedup_key:
                    existing_keys[r.dedup_key] = r.id
            collisions = [i for i, k in new_key_by_id.items() if k in existing_keys]
            dup_groups = {}
            for i, k in new_key_by_id.items():
                dup_groups.setdefault(k, []).append(i)
            dup_groups = {k: v for k, v in dup_groups.items() if len(v) > 1}
            print(f' SYM {sym} ref={ref} cand={len(cand)} by_src={dict(by_src)} rest_rekey={len(rest_rows)} collisions_vs_existing={len(collisions)} dup_newkey_groups={len(dup_groups)}', flush=True)
            total_cand += len(cand)
            total_del += len(collisions)
            total_rekey += len(rest_rows)
            if apply:
                with transaction.atomic():
                    # 1) delete collision losers (candidate whose new key hits existing non-rest row)
                    if collisions:
                        IntradayTick.objects.filter(id__in=collisions).delete()
                        print(f'  DELETED_COLLISION {sym} {date_str} n={len(collisions)}', flush=True)
                    # 2) blank rest keys (constraint excludes '')
                    if rest_rows:
                        rest_ids = [r.id for r in rest_rows if r.id in new_key_by_id]
                        IntradayTick.objects.filter(id__in=rest_ids).update(dedup_key='')
                    # 3) update prices for candidates (ws + rest survivors)
                    price_objs = []
                    for r in rows:
                        if r.id in cand and r.id not in collisions:
                            r.price = cand[r.id]
                            price_objs.append(r)
                    if price_objs:
                        IntradayTick.objects.bulk_update(price_objs, ['price'], batch_size=500)
                    # 4) set recomputed rest keys
                    key_objs = []
                    by_id = {r.id: r for r in rows}
                    for rid, nk in new_key_by_id.items():
                        if rid in collisions:
                            continue
                        by_id[rid].dedup_key = nk
                        key_objs.append(by_id[rid])
                    if key_objs:
                        IntradayTick.objects.bulk_update(key_objs, ['dedup_key'], batch_size=500)
                print(f'  APPLIED {sym} {date_str}', flush=True)
    print(f'TICKS_DONE mode={MODE} total_candidates={total_cand} collisions_vs_existing={total_del} rest_rekeyed={total_rekey}', flush=True)

elif MODE == 'bars':
    from data_ingest.tasks import _synthesize_bars_from_db_ticks
    for date_str in DATES:
        d, start, end = day_bounds(date_str)
        syms, _ = candidate_symbols(date_str)
        # also include symbols whose bars are anomalous even if ticks now clean
        bar_syms = list(IntradayBar.objects.filter(datetime__date=d, close__lt=1000).values_list('symbol', flat=True).distinct())
        all_syms = sorted(set(syms) | set(bar_syms))
        print(f'BARS_DATE {date_str} symbols={len(all_syms)}', flush=True)
        for sym in all_syms:
            ref = resolve_ref_close_for_symbol_date(sym, d)
            deleted = 0
            if ref is not None and ref >= 5000:
                bars = IntradayBar.objects.filter(symbol=sym, datetime__date=d, close__gt=0, close__lt=1000)
                bad_ids = [b.id for b in bars if (ref / float(b.close)) >= 100]
                if bad_ids:
                    deleted = IntradayBar.objects.filter(id__in=bad_ids).delete()[0]
            res = _synthesize_bars_from_db_ticks(sym, date_str)
            print(f' BARS {sym} {date_str} deleted_anomalous={deleted} synth={res}', flush=True)
    print('BARS_DONE', flush=True)

elif MODE == 'facts':
    from signal_intelligence.tasks import detect_and_store_global_whale_alerts
    from market_serving.materializers import materialize_session_facts
    for date_str in DATES:
        if date_str == '2026-12-28':
            continue
        r1 = detect_and_store_global_whale_alerts(symbol=None, session_date=date_str)
        print(f'FACTS_DETECT {date_str} {str(r1)[:160]}', flush=True)
        r2 = materialize_session_facts(symbol=None, session_date=date_str)
        print(f'FACTS_MAT {date_str} {str(r2)[:160]}', flush=True)
    print('FACTS_DONE', flush=True)

elif MODE == 'verify':
    for date_str in DATES:
        d, start, end = day_bounds(date_str)
        cur.execute("""
            SELECT COUNT(*), COUNT(DISTINCT t.symbol) FROM market_data_intraday_tick t
            JOIN LATERAL (SELECT COALESCE(adj_close, raw_close) AS ref FROM market_data_dailyprice
                          WHERE symbol=t.symbol AND date<=%s ORDER BY date DESC LIMIT 1) dp ON TRUE
            WHERE t.timestamp>=%s AND t.timestamp<%s AND t.price>0 AND t.price<1000
              AND dp.ref>=5000 AND dp.ref/t.price>=100
        """, [d, start, end])
        print('VERIFY_TICKS', date_str, cur.fetchone(), flush=True)
        cur.execute("""
            SELECT COUNT(*), COUNT(DISTINCT b.symbol) FROM market_data_intraday_bar b
            JOIN LATERAL (SELECT COALESCE(adj_close, raw_close) AS ref FROM market_data_dailyprice
                          WHERE symbol=b.symbol AND date<=%s ORDER BY date DESC LIMIT 1) dp ON TRUE
            WHERE b.datetime>=%s AND b.datetime<%s AND b.close>0 AND b.close<1000
              AND dp.ref>=5000 AND dp.ref/b.close>=100
        """, [d, start, end])
        print('VERIFY_BARS', date_str, cur.fetchone(), flush=True)
    print('VERIFY_DONE', flush=True)
elif MODE == 'whalefix':
    # Delete wrong-scale whale canonical+unified rows for tick-affected symbols, mark facts stale.
    # PRICE_REPAIR_DRY=1 -> counts only.
    from signal_intelligence.models import UnifiedAlert, WhaleAlertCanonical
    from market_serving.models import SessionFacts
    dry = os.environ.get('PRICE_REPAIR_DRY') == '1'
    for date_str in DATES:
        if date_str == '2026-12-28':
            continue
        d, start, end = day_bounds(date_str)
        cur.execute("SELECT DISTINCT symbol FROM market_data_intradaytick_bak_20261228 WHERE (timestamp AT TIME ZONE 'Asia/Ho_Chi_Minh')::date=%s AND price>0 AND price<1000 ORDER BY 1", [d])
        syms = [r[0] for r in cur.fetchall()]
        wc_qs = WhaleAlertCanonical.objects.filter(session_date=d, symbol__in=syms)
        ua_qs = UnifiedAlert.objects.filter(session_date=d, symbol__in=syms, source_ref__startswith='whale_tick:')
        sf_qs = SessionFacts.objects.filter(session_date=d, symbol__in=syms)
        print(f'WHALEFIX {date_str} affected_syms={len(syms)} canonical={wc_qs.count()} unified={ua_qs.count()} facts={sf_qs.count()}', flush=True)
        if not dry:
            with transaction.atomic():
                wc_qs.delete()
                ua_qs.delete()
                sf_qs.update(stale=True)
            print(f'WHALEFIX_APPLIED {date_str}', flush=True)
    print('WHALEFIX_DONE', flush=True)

print('REPAIR_SCRIPT_END', MODE, flush=True)
