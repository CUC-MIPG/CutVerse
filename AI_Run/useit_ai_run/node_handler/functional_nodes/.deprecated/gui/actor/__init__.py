"""Actor layer and agent implementations for GUI interaction."""

# TeachmodeActor - 同步版本 (支持 CUA 格式输出)
from .teachmode_actor import TeachmodeActor

# TeachmodeActorAsync - 异步流式版本 (支持实时思考过程输出)
from .teachmode_actor_async import TeachmodeActorAsync

__all__ = [
    "TeachmodeActor",
    "TeachmodeActorAsync",
]
