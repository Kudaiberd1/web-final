import asyncio
import json

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse

from app.services import events

router = APIRouter(prefix="/api", tags=["live updates"])


@router.get("/events")
async def stream(request: Request):
    async def feed():
        seen = events.latest()
        quiet = 0
        yield "retry: 3000\n\n"
        while not await request.is_disconnected():
            fresh = events.since(seen)
            for seq, meetup_id, kind in fresh:
                seen = seq
                yield f"data: {json.dumps({'meetup_id': meetup_id, 'type': kind})}\n\n"
            quiet = 0 if fresh else quiet + 1
            if quiet >= 15:
                quiet = 0
                yield ": ping\n\n"
            await asyncio.sleep(1)

    return StreamingResponse(
        feed(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
