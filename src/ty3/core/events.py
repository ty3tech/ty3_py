from enum import Enum
from typing import Any, Callable, Generic, TypeVar, Optional
# from beget.core.types import InterfaceError
import asyncio as aio
import types

ANONYMOUS_SUBSCRIBER = object()


EventHandler = type(Callable[(...), Optional[object]])
AsyncEventHandler = type(Callable[(...), types.CoroutineType])

class EventEnum(Enum):
    def __new__(cls, *args):      # this is the only change from above
        value = len(cls.__members__) + 1
        obj = object.__new__(cls)
        obj._value_ = value
        return obj


class EventArgs(dict[str, Any]):
    def __init__(self, **kwargs):
        self.kwargs: dict[str, Any] = kwargs
        
        if kwargs is not None:
            for key in kwargs:
                self.__setattr__(key, kwargs[key])

class ITrigger:
    def on(self, callback: EventHandler):
        raise Exception(self, self.on)
        
    def off(self, callback: Optional[EventHandler] = None):
        raise Exception(self, self.off)

    
class IEvent(ITrigger):
    def emit(self, **kwargs):
        raise Exception(self, self.emit)

class Event(IEvent):
    def __init__(self, event_id = None) -> None:
        self.id = event_id
        self.subscribers: dict[object, list[EventHandler]] = {}

    @property
    def length(self):
        return len(self.subscribers)
    
    def subscribe(self, subscriber, delegate: Callable):
        if subscriber not in self.subscribers:
            self.subscribers[subscriber] = [delegate]
        else:
            self.subscribers[subscriber].append(delegate)

    def unsubscribe(self, subscriber, delegate: Callable = None):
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

    def emit(self, **kwargs):
        for subscriber in self.subscribers:
            for delegate in self.subscribers[subscriber]:
                delegate(**kwargs)



class AsyncEvent:
    def __init__(self, ) -> None:
        self.__callbacks: list[AsyncEventHandler] = []
        
    def on(self, callback: AsyncEventHandler):
        self.__callbacks.append(callback)
        
    def off(self, callback: AsyncEventHandler | None = None):
        if callback:
            self.__callbacks.remove(callback)
        else:
            self.__callbacks.clear()
        
    async def emit(self, *args):
        await aio.gather(*map(lambda c: c(*args), self.__callbacks))


class EventManager:
    def __init__(self):
        self.not_empty = Event()
        self.empty = Event()
        self.__events: dict[str,Event] = {}
    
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
        
    def emit(self, event_id, **kwargs):
        if event_id in self.__events:
            self.__events[event_id].emit(**kwargs)
    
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
        
    def on(self, callback: EventHandler):
        self.__ev_mgr.on(self.__event_id, callback)
    
    def off(self, callback: Optional[EventHandler] = None):
        return self.__ev_mgr.off(self.__event_id, callback)
    
    def subscribe(self, subscriber, delegate: Callable):
        self.__ev_mgr.subscribe(subscriber, self.__event_id, delegate)

    def unsubscribe(self, subscriber, delegate: Callable = None):
        self.__ev_mgr.unsubscribe(subscriber, self.__event_id, delegate)
    
    def emit(self, **kwargs):
        return self.__ev_mgr.emit(self.__event_id, **kwargs)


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