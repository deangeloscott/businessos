"""Adapt Hermes's native owner client to Aura's JSON-lines transport.

Run with Hermes's Python and source root. Authentication, owner discovery and
startup remain native. Closing this viewer never shuts down the gateway.
"""
import asyncio
import json
from pathlib import Path
import sys


async def bridge(root):
    sys.path.insert(0, str(Path(root).resolve()))
    import hermes_bootstrap
    hermes_bootstrap.harden_import_path()
    from hermes_cli.gateway_client import connect_gateway, GatewayRPCError

    def emit(frame):
        print(json.dumps(frame, ensure_ascii=True), flush=True)

    async with connect_gateway() as client:
        async def events():
            while True:
                frame = await client.events.get()
                if isinstance(frame, Exception):
                    raise frame
                emit(frame)

        async def request(frame):
            ident = frame.get('id')
            try:
                result = await client.rpc(frame['method'], _timeout=float('inf'), **(frame.get('params') or {}))
                if ident is not None:
                    emit({'jsonrpc': '2.0', 'id': ident, 'result': result})
            except GatewayRPCError as error:
                emit({'jsonrpc': '2.0', 'id': ident, 'error': {'code': error.code or -32000, 'message': str(error), 'data': error.data}})

        async def inputs():
            pending = set()
            try:
                while True:
                    line = await asyncio.to_thread(sys.stdin.readline)
                    if not line:
                        return
                    frame = json.loads(line)
                    if 'method' not in frame:
                        # Replies to native approval/clarification requests retain
                        # the owner's ID; client.rpc owns IDs for our requests.
                        await client.websocket.send(json.dumps(frame))
                    else:
                        task = asyncio.create_task(request(frame))
                        pending.add(task)
                        task.add_done_callback(pending.discard)
            finally:
                for task in pending:
                    task.cancel()
                await asyncio.gather(*pending, return_exceptions=True)

        tasks = [asyncio.create_task(events()), asyncio.create_task(inputs())]
        try:
            done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                task.result()
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)


if __name__ == '__main__':
    try:
        asyncio.run(bridge(sys.argv[1]))
    except Exception as error:
        print(str(error), file=sys.stderr)
        sys.exit(1)
