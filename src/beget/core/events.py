from enum import Enum
from typing import Any, Callable, Generic, TypeVar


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


class Event:
    def __init__(self, event_id):
        self.id = event_id
        self.subscribers: dict[object, list[Callable[[EventPublisher, Event, EventArgs], Any]]] = {}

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

    def invoke(self, publisher, eargs: EventArgs):
        for subscriber in self.subscribers:
            for delegate in self.subscribers[subscriber]:
                delegate(publisher, self, eargs)


class EventManager:
    events: dict[object, Event] = {}
        
    def add_subscriber(subscriber, event_id, delegate: Callable = None):
        event = EventManager._add_event(event_id)
        event.subscribe(subscriber, delegate or subscriber._on_event)
        
    def remove_subscriber(subscriber, event_id, delegate: Callable = None):
        event = EventManager._add_event(event_id)
        event.unsubscribe(subscriber, delegate)
    
    def publish_event(publisher, event_id, eargs: EventArgs):
        event = EventManager._add_event(event_id)
        event.invoke(publisher, eargs)
    
    def _add_event(event_id) -> Event:
        if not event_id in EventManager.events:
            event = Event(event_id)
            EventManager.events[event_id] = event
            return event
        else:
            return EventManager.events[event_id]


class EventPublisher:
    def publish(self, event_id, eargs: EventArgs = None, **kwargs):
        eargs = eargs or EventArgs(**kwargs)
        
        if eargs.kwargs is None:
            eargs.kwargs = kwargs
            
        EventManager.publish_event(self, event_id, eargs)
    

class EventSubscriber:
    def subscribe(self, event_id, delegate: Callable[[EventPublisher, Event, EventArgs], Any] = None):
        EventManager.add_subscriber(self, event_id, delegate or self._on_event)
    
    def _on_event(self, publisher: EventPublisher, event: Event, eargs: EventArgs):
        pass
    
    
TEvent = TypeVar('TEvent', bound=Event)
TArgs = TypeVar('TArgs', bound=EventArgs)
    
class EventSubsciber(Generic[TEvent, TArgs]):
    def subscribe(self, event_id, delegate: Callable[[EventPublisher, TEvent, TArgs], Any] = None):
        EventManager.add_subscriber(self, event_id, delegate or self._on_event)
    
    def _on_event(self, publisher: EventPublisher, event: TEvent, eargs: TArgs):
        pass