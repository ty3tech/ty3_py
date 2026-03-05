from .__init__ import *
from enum import Enum
from typing import Any, Callable, Generic, TypeVar, Optional, Protocol
from .types import InterfaceError
import asyncio as aio
import types

ANONYMOUS_SUBSCRIBER = object()



class EventArgs:
    @staticmethod
    def empty(event_id):
        return EventArgs(event_id)
    
    def __init__(self, event_id, *args, source=None, **kwargs):
        self.__event_id = event_id
        self.__source = source
        self.__args = args
        self.__kwargs: dict[str, Any] = kwargs
        self.__timestamp = now()

        if kwargs is not None:
            for key in kwargs:
                self.__setattr__(key, kwargs[key])
                
    @property
    def event_id(self):
        return self.__event_id
    
    @property
    def source(self):
        return self.__source

    @property
    def args(self):
        return self.__args

    @property
    def kwargs(self):
        return self.__kwargs
    
    @property
    def timestamp(self):
        return self.__timestamp
    
    def get(self, key: str | int, default=None):
        """Get a value from the event arguments."""
        if isinstance(key, int):
            if key >= 0 and key < len(self.args):
                return self.args[key]
            else:
                return default
        elif isinstance(key, str):
            if self.has(key):
                return getattr(self, key)
            else:
                return default
        else:
            return default
    
    def get_or_fail(self, key: str | int):
        """Get a value from the event arguments or raise an error if it does not exist."""
        result = self.get(key)
        if result is None:
            raise KeyError(f"Key '{key}' not found in event arguments.")
        return result

    def has(self, key: str | int) -> bool:
        """Check if the event arguments contain a specific key."""
        if isinstance(key, int):
            return key >= 0 and key < len(self.args)
        elif isinstance(key, str):
            return hasattr(self, key)

    def __str__(self):
        return f"EventArgs(event_id={self.event_id}, timestamp={self.timestamp}, source={self.source}, args={self.args}, kwargs={self.kwargs})"
    
    def __repr__(self):
        return self.__str__()
        
        
class EventHandler(Protocol):
    def __call__(self, eargs: EventArgs) -> Optional[object]: ...
    
    
class AsyncEventHandler(Protocol):
    def __call__(self, eargs: EventArgs) -> types.CoroutineType: ...



class EventEnum(Enum):
    def __new__(cls, *args):      # this is the only change from above
        value = len(cls.__members__) + 1
        obj = object.__new__(cls)
        obj._value_ = value
        return obj


class ITrigger:
    def on(self, callback: EventHandler):
        raise InterfaceError(self, self.on)      
        
    def off(self, callback: Optional[EventHandler] = None):
        raise InterfaceError(self, self.off)

    
class IEvent(ITrigger):
    @property
    def event_id(self):
        raise InterfaceError(self, self.event_id)
        
    def emit(self, *args, source=None, **kwargs):
        raise InterfaceError(self, self.emit)

    def emit_args(self, eargs: EventArgs=None):
        raise InterfaceError(self, self.emit_args)
    
    def subscribe(self, subscriber, delegate: EventHandler):
        raise InterfaceError(self, self.subscribe)

    def unsubscribe(self, subscriber, delegate: EventHandler = None):
        raise InterfaceError(self, self.unsubscribe)
    


class EventSubscription:
    def __init__(self, event: IEvent, subscriber, handler: EventHandler):
        self.__event = event
        self.__subscriber = subscriber
        self.__handler = handler
        self.__is_suppressed = False
        
    @property
    def event(self):
        return self.__event
    
    @property
    def subscriber(self):
        return self.__subscriber
    
    @property
    def handler(self):
        return self.__handler
    
    @property
    def is_suppressed(self):
        return self.__is_suppressed
    
    def suppress(self):
        if not self.__is_suppressed:
            self.__is_suppressed = True
            return True
        return False
    
    def release(self):
        if self.__is_suppressed:
            self.__is_suppressed = False
            return True
        return False


class Event(IEvent):
    def __init__(self, event_id = None, source=None) -> None:
        self.__event_id = event_id
        self.__source = source
        self.__subscribers: dict[object, list[EventSubscription]] = {}

    @property
    def event_id(self):
        return self.__event_id
    
    @property
    def subscribers(self):
        return self.__subscribers

    @property
    def length(self):
        return len(self.subscribers)
    
    @property
    def has_subscribers(self) -> bool:
        return self.length > 0
    
    def subscribe(self, subscriber, delegate: EventHandler):
        if subscriber not in self.subscribers:
            self.subscribers[subscriber] = []
        self.subscribers[subscriber].append(EventSubscription(self, subscriber, delegate))

    def unsubscribe(self, subscriber, delegate: EventHandler = None):
        if subscriber in self.subscribers:
            if delegate is not None:
                self.subscribers[subscriber].remove(delegate)
                
                if len(self.subscribers[subscriber]) < 1:
                    del self.subscribers[subscriber]
            else:
                del self.subscribers[subscriber]
    
    def on(self, callback):
        self.subscribe(ANONYMOUS_SUBSCRIBER, callback)
        
    def off(self, callback = None):
        self.unsubscribe(ANONYMOUS_SUBSCRIBER, callback)

    def emit(self, *args, source=None, **kwargs):
        if self.has_subscribers:
            return self.emit_args(EventArgs(self.event_id, *args, source=source, **kwargs))

    def emit_args(self, eargs: EventArgs=None):
        for subscriber in self.subscribers:
            for subscription in self.subscribers[subscriber]:
                if not subscription.is_suppressed:
                    subscription.handler(eargs if eargs else EventArgs.empty(self.event_id))
    
    def suppress(self, subscriber = None, delegate: Callable = None):
        if subscriber is not None:
            if subscriber in self.subscribers:
                for subscription in self.subscribers[subscriber]:
                    if delegate is None or subscription.handler == delegate:
                        subscription.suppress()
        else:
            for subscriber in self.subscribers:
                for subscription in self.subscribers[subscriber]:
                    subscription.suppress()
    
    def release(self, subscriber = None, delegate: Callable = None):
        if subscriber is not None:
            if subscriber in self.subscribers:
                for subscription in self.subscribers[subscriber]:
                    if delegate is None or subscription.handler == delegate:
                        subscription.release()
        else:
            for subscriber in self.subscribers:
                for subscription in self.subscribers[subscriber]:
                    subscription.release()


class AsyncEvent:
    def __init__(self, event_id) -> None:
        self.__event_id = event_id
        self.__callbacks: list[AsyncEventHandler] = []
        
    def on(self, callback: AsyncEventHandler):
        self.__callbacks.append(callback)
        
    def off(self, callback: AsyncEventHandler | None = None):
        if callback:
            self.__callbacks.remove(callback)
        else:
            self.__callbacks.clear()
        
    async def emit(self, *args, source=None, **kwargs):
        await self.emit_args(EventArgs(self.__event_id, *args, source=source, **kwargs))

    async def emit_args(self, eargs: EventArgs=None):
        await aio.gather(*map(lambda c: c(eargs if eargs else EventArgs.empty(self.__event_id)), self.__callbacks))


class EventManager:
    def __init__(self):
        # TODO: make sure this still works with the addition of suppression and release of events
        # add helper methods here to suppress/release
        self.not_empty = Event()
        self.empty = Event()
        self.__events: dict[str, Event] = {}
    
    @property
    def has_subscribers(self) -> bool:
        if len(self.__events) < 1:
            return False
        for event in self.__events.values():
            if event.has_subscribers:
                return True
        return False

    def hook(self, event: str) -> IEvent:
        return EventHook(self, event)
    
    def on(self, event_id, callback):
        self.subscribe(ANONYMOUS_SUBSCRIBER, event_id, callback)
        
    def off(self, event_id, callback = None):
        self.unsubscribe(ANONYMOUS_SUBSCRIBER, event_id, callback)
        
    def subscribe(self, subscriber, event_id, delegate: EventHandler = None):
        event = self._add_event(event_id)
        event.subscribe(subscriber, delegate or subscriber._on_event)
        
        if len(self.__events) == 1:
            self.not_empty.emit()
        
    def unsubscribe(self, subscriber, event_id, delegate: EventHandler = None):
        event = self._add_event(event_id)
        event.unsubscribe(subscriber, delegate)
        
        if self.__events[event].length == 0:
            del self.__events[event]
            
            if len(self.__events) == 0:
                self.empty.emit()
    
    def publish_event(self, publisher, event_id, eargs: EventArgs):
        event = self._add_event(event_id)
        event.emit(publisher, eargs)

    def emit(self, event_id, *args, source=None, **kwargs):
        return self.emit_args(EventArgs(event_id, *args, source=source, **kwargs))

    def emit_args(self, eargs: EventArgs):
        if eargs is None:
            return
        
        if eargs.event_id in self.__events:
            self.__events[eargs.event_id].emit_args(eargs)

    def _add_event(self, event_id) -> Event:
        if not event_id in self.__events:
            event = Event(event_id)
            self.__events[event_id] = event
            return event
        else:
            return self.__events[event_id]


class EventHook(IEvent):
    def __init__(self, ev_mgr: EventManager, event_id) -> None:
        self.__ev_mgr = ev_mgr
        self.__event_id = event_id
        
    @property
    def event_id(self):
        return self.__event_id
        
    def on(self, callback: EventHandler):
        self.__ev_mgr.on(self.__event_id, callback)
    
    def off(self, callback: Optional[EventHandler] = None):
        return self.__ev_mgr.off(self.__event_id, callback)
    
    def subscribe(self, subscriber, delegate: Callable):
        self.__ev_mgr.subscribe(subscriber, self.__event_id, delegate)

    def unsubscribe(self, subscriber, delegate: Callable = None):
        self.__ev_mgr.unsubscribe(subscriber, self.__event_id, delegate)

    def emit(self, *args, source=None, **kwargs):
        return self.__ev_mgr.emit(self.__event_id, *args, source=source, **kwargs)

    def emit_args(self, eargs: EventArgs=None):
        return self.__ev_mgr.emit_args(eargs)


class EventPublisher:
    def publish(self, event_id, eargs: EventArgs = None, **kwargs):
        eargs = eargs or EventArgs(**kwargs)
        
        if eargs.kwargs is None:
            eargs.kwargs = kwargs
            
        EventManager.publish_event(self, event_id, eargs)
    

class EventSubscriber:
    def subscribe(self, event_id, delegate: EventHandler = None):
        EventManager.subscribe(self, event_id, delegate or self._on_event)
    
    def _on_event(self, publisher: EventPublisher, event: Event, eargs: EventArgs):
        pass
    
    
TEvent = TypeVar('TEvent', bound=Event)
TArgs = TypeVar('TArgs', bound=EventArgs)
    
class EventSubsciber(Generic[TEvent, TArgs]):
    def subscribe(self, event_id, delegate: Callable[[EventPublisher, TEvent, TArgs], Any] = None):
        EventManager.subscribe(self, event_id, delegate or self._on_event)
    
    def _on_event(self, publisher: EventPublisher, event: TEvent, eargs: TArgs):
        pass