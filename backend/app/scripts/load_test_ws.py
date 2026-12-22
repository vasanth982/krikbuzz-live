"""
WebSocket fan-out load test for Krikbuzz Live.

Connects N concurrent WebSocket clients (default: 50) to /ws?matchId=demo&since=<seq>,
measures how fast a live ball broadcast reaches all connected clients, checks sequence
ordering, and reports real measured statistics (p50, p95, max fan-out spread).

Usage:
    python -m app.scripts.load_test_ws --url ws://localhost:8000/ws --match-id demo --clients 50 --duration 12
"""
import argparse
import asyncio
import json
import statistics
import time
from typing import Dict, List

import websockets


async def run_client(
    client_idx: int,
    uri: str,
    received_times: Dict[int, List[float]],
    seq_errors: List[str],
    connected_event: asyncio.Event,
    connected_counter: List[int],
    total_clients: int,
    stop_event: asyncio.Event,
    since_seq: int,
) -> None:
    last_seq = since_seq
    try:
        async with websockets.connect(uri, ping_interval=20, open_timeout=15) as ws:
            connected_counter[0] += 1
            if connected_counter[0] >= total_clients:
                connected_event.set()

            while not stop_event.is_set():
                try:
                    raw = await asyncio.wait_for(ws.recv(), timeout=1.0)
                except asyncio.TimeoutError:
                    continue
                recv_ts = time.perf_counter()
                msg = json.loads(raw)
                if msg.get("type") == "ball":
                    seq = int(msg["seq"])
                    if seq <= last_seq:
                        seq_errors.append(
                            f"client={client_idx} out-of-order/dup seq={seq} (prev={last_seq})"
                        )
                    last_seq = seq
                    received_times.setdefault(seq, []).append(recv_ts)
    except Exception as exc:
        seq_errors.append(f"client={client_idx} error={exc}")


async def main_async(args) -> int:
    uri = f"{args.url}?matchId={args.match_id}&since={args.since}"
    received_times: Dict[int, List[float]] = {}
    seq_errors: List[str] = []
    connected_counter = [0]
    connected_event = asyncio.Event()
    stop_event = asyncio.Event()

    print(f"Starting {args.clients} concurrent WebSocket clients -> {uri}")
    tasks = [
        asyncio.create_task(
            run_client(
                i,
                uri,
                received_times,
                seq_errors,
                connected_event,
                connected_counter,
                args.clients,
                stop_event,
                args.since,
            )
        )
        for i in range(args.clients)
    ]

    try:
        await asyncio.wait_for(connected_event.wait(), timeout=20.0)
        print(f"All {connected_counter[0]}/{args.clients} clients connected.")
    except asyncio.TimeoutError:
        print(f"Timeout waiting for all clients: {connected_counter[0]}/{args.clients} connected.")

    await asyncio.sleep(args.duration)
    stop_event.set()
    await asyncio.gather(*tasks, return_exceptions=True)

    seqs = sorted(received_times.keys())
    print(f"\n=== Load Test Summary ===")
    print(f"Connected clients : {connected_counter[0]}/{args.clients}")
    print(f"Unique balls seen : {len(seqs)}")
    print(f"Sequence/conn errs: {len(seq_errors)}")

    spreads_ms: List[float] = []
    full_delivery_balls = 0
    for seq in seqs:
        ts_list = received_times[seq]
        if len(ts_list) == args.clients:
            full_delivery_balls += 1
        if len(ts_list) >= 2:
            spread_ms = (max(ts_list) - min(ts_list)) * 1000.0
            spreads_ms.append(spread_ms)

    print(f"Balls delivered to all {args.clients} clients: {full_delivery_balls}/{len(seqs)}")
    if spreads_ms:
        print(f"Fan-out spread (min/avg/p95/max ms): "
              f"{min(spreads_ms):.1f} / {statistics.mean(spreads_ms):.1f} / "
              f"{sorted(spreads_ms)[int(len(spreads_ms) * 0.95)]:.1f} / {max(spreads_ms):.1f}")
        within_1s = all(s < 1000.0 for s in spreads_ms)
        print(f"Sub-1s fan-out SLA: {'PASS' if within_1s else 'FAIL'}")
    else:
        print("No multi-client ball spreads measured.")

    if seq_errors:
        print("Sample errors:", seq_errors[:5])
        return 1
    return 0 if (connected_counter[0] == args.clients and full_delivery_balls > 0) else 1


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="ws://127.0.0.1:8000/ws")
    parser.add_argument("--match-id", default="demo")
    parser.add_argument("--clients", type=int, default=50)
    parser.add_argument("--duration", type=float, default=10.0)
    parser.add_argument("--since", type=int, default=0)
    args = parser.parse_args()
    return asyncio.run(main_async(args))


if __name__ == "__main__":
    raise SystemExit(main())

