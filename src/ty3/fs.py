from __future__ import annotations
import datetime
import enum
import threading
import asyncio
from ty3.__init__ import is_null_or_empty
from ty3.log import *
from ty3.linq import *
from io import TextIOWrapper
from genericpath import exists
import os
import pathlib
import pathvalidate
import traceback
import shutil
from typing import Any, Callable, Dict, Iterable, Union, Set, TypeAlias
import hashlib


PATH_TYPE_FILE = "$PATH_TYPE_FILE$"
PATH_TYPE_DIR = "$PATH_TYPE_DIR$"

class RollingFileConvention(enum.Enum):
    DATE = 0
    INCREMENT = 1
    

class PathRel(enum.Enum):
    ABSOLUTE = 0
    RELATIVE = 1
    NAME = 2

spacer = "    "


class PathNode:
    pass

PathType: TypeAlias = Union[str, PathNode, pathlib.Path]


class DataFileType(Enum):
    YAML = "yaml"
    JSON = "json"
    UNKNOWN = "unknown"

class PathStatType(enum.Enum):
    ATIME = "st_atime"
    ATIME_NS = "st_atime_ns"
    BLKSIZE = "st_blksize"
    BLOCKS = "st_blocks"
    CTIME = "st_ctime"
    CTIME_NS = "st_ctime_ns"
    DEV = "st_dev"
    GID = "st_gid"
    INO = "st_ino"
    MODE = "st_mode"
    MTIME = "st_mtime"
    MTIME_NS = "st_mtime_ns"
    NLINK = "st_nlink"
    RDEV = "st_rdev"
    SIZE = "st_size"
    UID = "st_uid"


class PathFilterValueType(enum.Enum):
    TEXT = "text"
    NUMBER = "number"
    DATETIME = "datetime"
    BOOLEAN = "boolean"


class PathFilterMatchType(enum.Enum):
    EQUAL = "equal"
    NOT_EQUAL = "not_equal"
    STARTSWITH = "startswith"
    ENDSWITH = "endswith"
    CONTAINS = "contains"
    GREATER = "greater"
    LESSER = "lesser"
    CUSTOM = "custom"


class PathFilterGrouping(enum.Enum):
    AND = "and"
    OR = "or"
    NOT = "not"


class PathFilterType:
    def __init__(self, name: str, filter_type: PathFilterValueType, stat: PathStatType = None, value_func: Callable[[PathType], Any] = None,
                filter_func: Callable[[PathType], bool] = None, compare_func: Callable[[PathType, PathType], int] = None,
                sort_func: Callable[[Iterable[PathType]], Iterable[PathType]] = None):
        self.__name = name
        self.__filter_type = filter_type
        self.__stat = stat
        self.__value_func = value_func
        self.__filter_func = filter_func
        self.__compare_func = compare_func
        self.__sort_func = sort_func

    @property
    def name(self) -> str:
        return self.__name
    
    @property
    def filter_type(self) -> PathFilterValueType:
        return self.__filter_type
    
    @property
    def stat(self) -> PathStatType:
        return self.__stat
    
    @property
    def value_func(self) -> Callable[[PathType], Any]:
        return self.__value_func

    @property
    def filter_func(self) -> Callable[[PathType], bool]:
        return self.__filter_func
    
    @property
    def compare_func(self) -> Callable[[PathType, PathType], int]:
        return self.__compare_func

    @property
    def sort_func(self) -> Callable[[Iterable[PathType]], Iterable[PathType]]:
        return self.__sort_func


class PathFilterTypes:
    NAME = PathFilterType("name", PathFilterValueType.TEXT, value_func=lambda p: path(p).name)
    EXT = PathFilterType("ext", PathFilterValueType.TEXT, value_func=lambda p: path(p).ext)
    SIZE = PathFilterType("size", PathFilterValueType.NUMBER, stat=PathStatType.SIZE, value_func=lambda p: path(p).stats.size)
    MODIFIED = PathFilterType("modified", PathFilterValueType.DATETIME, stat=PathStatType.MTIME, value_func=lambda p: datetime.datetime.fromtimestamp(path(p).stats.mtime))
    ACCESSED = PathFilterType("accessed", PathFilterValueType.DATETIME, stat=PathStatType.ATIME, value_func=lambda p: datetime.datetime.fromtimestamp(path(p).stats.atime))
    CREATED = PathFilterType("created", PathFilterValueType.DATETIME, stat=PathStatType.CTIME, value_func=lambda p: datetime.datetime.fromtimestamp(path(p).stats.ctime))
    DIR = PathFilterType("dir", PathFilterValueType.BOOLEAN, value_func=lambda p: path(p).is_dir)
    FILE = PathFilterType("file", PathFilterValueType.BOOLEAN, value_func=lambda p: path(p).is_file)
    EMPTY = PathFilterType("empty", PathFilterValueType.BOOLEAN, value_func=lambda p: (path(p).is_file and path(p).stats.size == 0) or (path(p).is_dir and len(path(p).children) == 0))


class PathFilterBase:
    DEFAULT_GROUPING = PathFilterGrouping.AND
    
    def __init__(self, inclusive: bool, match_func: Callable[[PathNode], bool]):
        self.inclusive = inclusive
        self.match_func = match_func


class PathFilter(PathFilterBase):
    def __init__(self, filter_type: PathFilterType, value: Any = None, match_type: PathFilterMatchType = PathFilterMatchType.EQUAL, inclusive: bool = True, match_func: Callable[[PathNode], bool] = None):
        self.filter_type = filter_type
        self.value = value
        if match_func is not None:
            super().__init__(inclusive, match_func)
            self.match_type = PathFilterMatchType.CUSTOM
        else:
            self.match_type = match_type
            super().__init__(inclusive, lambda x: (
                filter_type.value_func(x) == value if match_type == PathFilterMatchType.EQUAL else
                filter_type.value_func(x) != value if match_type == PathFilterMatchType.NOT_EQUAL else
                filter_type.value_func(x).startswith(value) if match_type == PathFilterMatchType.STARTSWITH else
                filter_type.value_func(x).endswith(value) if match_type == PathFilterMatchType.ENDSWITH else
                value in filter_type.value_func(x) if match_type == PathFilterMatchType.CONTAINS else
                filter_type.value_func(x) > value if match_type == PathFilterMatchType.GREATER else
                filter_type.value_func(x) < value if match_type == PathFilterMatchType.LESSER else
                True
            ))
            

class PathFilterGroup(PathFilterBase):
    def __init__(self, filters: PathFilterBase | list[PathFilterBase], grouping: PathFilterGrouping = PathFilterGrouping.AND, inclusive: bool = True):
        if isinstance(filters, PathFilterBase):
            filters = [filters]
        self.filters = filters
        self.grouping = grouping
        super().__init__(inclusive, self.__is_match)

    def __is_match(self, node: PathNode) -> bool:
        match_count = 0
        for filter in self.filters:
            if is_filter_include(node, filter):
                match_count += 1

        if self.grouping == PathFilterGrouping.AND:
            return match_count == len(self.filters)
        elif self.grouping == PathFilterGrouping.OR:
            return match_count > 0
        elif self.grouping == PathFilterGrouping.NOT:
            return match_count == 0
        else:
            error(f"Invalid PathFilterGrouping: {self.grouping}")
            return False
            

class PathSort:
    def __init__(self, filter: PathFilterType, ascending: bool = True):
        self.__filter = filter
        self.__ascending = ascending

    @property
    def filter(self) -> PathFilterType:
        return self.__filter

    @property
    def ascending(self) -> bool:
        return self.__ascending
    

def is_filter_include(node: PathNode, filters: PathFilterBase | list[PathFilterBase] | None, default_include: bool = False) -> bool:
    if filters is None:
        return True
    
    if isinstance(filters, PathFilterBase):
        filters = [filters]

    if len(filters) == 0:
        return False
    
    match_count = 0

    for filter in filters:
        if filter.match_func(node):
            if filter.inclusive:
                match_count += 1
        
    if PathFilterBase.DEFAULT_GROUPING == PathFilterGrouping.AND:
        return match_count == len(filters)
    elif PathFilterBase.DEFAULT_GROUPING == PathFilterGrouping.OR:
        return match_count > 0
    elif PathFilterBase.DEFAULT_GROUPING == PathFilterGrouping.NOT:
        return match_count == 0            
    
    return default_include


def is_filter_exclude(node: PathNode, filters: PathFilterBase | list[PathFilterBase] | None, default_exclude: bool = False) -> bool:
    if filters is None :
        return False
    
    if isinstance(filters, PathFilterBase):
        filters = [filters]

    if len(filters) == 0:
        return False
    
    match_count = 0

    for filter in filters:
        if not filter.match_func(node) or not filter.inclusive:
            match_count += 1

    if PathFilterBase.DEFAULT_GROUPING == PathFilterGrouping.AND:
        return match_count == len(filters)
    elif PathFilterBase.DEFAULT_GROUPING == PathFilterGrouping.OR:
        return match_count > 0
    elif PathFilterBase.DEFAULT_GROUPING == PathFilterGrouping.NOT:
        return match_count == 0            

    return default_exclude


class PathStats:
    def __init__(self, path: pathlib.Path):
        if path is not None and path.exists():
            stats_func = getattr(path, "stat", None)
            if callable(stats_func):
                self.__stats = stats_func()
            
            if self.__stats is None:
                stats_func = getattr(path, "stats", None)
                if callable(stats_func):
                    self.__stats = stats_func()

            if self.__stats is None:
                error(f"PathStats: path {path} does not have stat or stats attribute")
                self.__stats = {}
        else:
            self.__stats = {}
        
        # TODO: add sequence fields and all other stat types
        # TODO: cross-platform support (only tested on Linux)
    
    @property
    def atime(self) -> float:
        return self.get_float(PathStatType.ATIME, -1.0)
    
    @property
    def ctime(self) -> float:
        return self.get_float(PathStatType.CTIME, -1.0)
        
    @property
    def mtime(self) -> float:
        return self.get_float(PathStatType.MTIME, -1.0)

    @property
    def size(self) -> int:
        return self.get_int(PathStatType.SIZE, -1)
    
    @property
    def blksize(self) -> int:
        return self.get_int(PathStatType.BLKSIZE, -1)
    
    @property
    def blocks(self) -> int:
        return self.get_int(PathStatType.BLOCKS, -1)
            
    def get_int(self, name: str | PathStatType, default = -1) -> int:
        if isinstance(name, PathStatType):
            name = name.value
        
        return int(getattr(self.__stats, name, default))
    
    def get_float(self, name: str | PathStatType, default = -1.0) -> float:
        if isinstance(name, PathStatType):
            name = name.value
            
        return float(getattr(self.__stats, name, default))


class PathNode:
    INCLUDE_EXT_DOT = True
    
    @staticmethod
    def _get_path(node: PathType) -> pathlib.Path | None:
        if isinstance(node, PathNode):
            return node.path
        elif isinstance(node, str):
            return pathlib.Path(node)
        elif isinstance(node, pathlib.Path):
            return node
        else:
            error(f"invalid path node type: {node}")
            return None
        
    @staticmethod
    def is_valid_path_str(path: str) -> bool:
        try:
            pathvalidate.validate_filepath(path, platform="auto")
            return True
        except pathvalidate.ValidationError as ex:
            return False

    class __PathNodeIterator:
        def __init__(self, node):
            self.node = node
            self.index = 0
        
        def __next__(self):
            if self.index < len(self.node.children):
                result = self.node.children[self.index]
                self.index += 1
                return result
            else:
                raise StopIteration
    
    
    def __init__(self, path: PathType, is_parent_dir = False, root_dir: PathNode | None = None):
        _path = PathNode._get_path(path)

        if _path is None:
            raise ValueError(f"invalid path: {path}")
            
        itilde = str(_path).find("~")
        if itilde >= 0:
            if itilde == 0 and root_dir is None:
                root_dir = PathNode(pathlib.Path.home())
            _path = pathlib.Path.expanduser(_path)

        self.__root_dir = root_dir

        if not os.path.isabs(_path):
            _path = pathlib.Path(self.root_dir.path, _path)
            
        if isinstance(_path, str):
            _path =  pathlib.Path(_path)

        self.__path = _path
        self.__is_parent_dir = is_parent_dir
        self.__parent = None
        self.__parents = None
        self.__children = None
        self.__checksum = None
        
        self.__stats = PathStats(self.path)
        
        # if self.exists:
        #     if getattr(path, "stat"):
        #         self.stats = path.stat()
        #     elif getattr(path, "stats"):
        #         self.stats = path.stats()
    
        #     self.size: int = self.stats.st_size
        # else:
        #     self.stats = {}
        #     self.size = 0
            
        parts = self.name.split(".")
        if len(parts) > 1:
            self.__ext = f".{parts[-1]}" if PathNode.INCLUDE_EXT_DOT else parts[-1]
        else:
            self.__ext = ""
            
        # self.ext: str = ext if (self.is_file or (not self.exists and ext is not None and ext != "")) else "/"
        # self.rel_path: str = path
        # self.full_path: str = f"{path}{'/' if not path.endswith('/') else ''}{self.name}"
    
    @property
    def is_dir(self) -> bool:
        if self.exists:
            return self.__is_parent_dir or self.path.is_dir()
        else:
            return self.ext is None or self.ext == ""
    
    @property
    def is_file(self) -> bool:
        if self.exists:
            return self.path.is_file()
        else:
            return self.ext is not None and self.ext != ""
    
    @property 
    def name(self) -> str:
        return self.path.name
    
    @property
    def ext(self) -> str:
        return self.__ext
    
    @property 
    def name_without_ext(self) -> str:
        if self.is_file:
            return self.name.replace(f"{self.ext}", "")
        else:
            return self.name
    
    @property
    def exists(self) -> bool:
        return exists(self.path)
    
    @property 
    def absolute(self) -> str:
        return str(self.path.absolute())
    
    @property
    def checksum(self):
        if not self.exists or not self.is_file:
            return None
        
        if self.__checksum is None:
            md5_hash = hashlib.md5()
            with open(self.absolute, "rb") as f:
                for chunk in iter(lambda: f.read(4096), b""):
                    md5_hash.update(chunk)
            self.__checksum = md5_hash.hexdigest()
        return self.__checksum
    
    @property
    def has_root(self) -> bool:
        return self.__root_dir is not None
        
    @property 
    def root_dir(self) -> "PathNode":
        if self.__root_dir:
            return self.__root_dir
        else:
            return get_cwd()
    
    @property 
    def relative(self) -> str:
        try:
            rel = pathlib.Path.relative_to(self.path, self.root_dir.path)
            if rel is not None:
                return str(rel)
        except Exception as ex:
            error(f"relative path error: {ex}")
        return self.absolute
    
    @property
    def path(self) -> pathlib.Path:
        return self.__path
    
    @property
    def stats(self) -> PathStats:
        return self.__stats
    
    @property
    def parent(self) -> "PathNode":
        if not self.__parent:
            self.__parent = PathNode(self.path.parent, True, root_dir=self.__root_dir)
        return self.__parent
    
    @property
    def children(self) -> list["PathNode"]:
        if not self.__children:
            self.__children = []
            if self.exists and self.is_dir:
                for child in os.listdir(self.path):
                    self.__children.append(PathNode(pathlib.Path(self.path, child), root_dir=self))
        return self.__children
    
    @property
    def parents(self) -> list["PathNode"]:
        if not self.__parents:
            self.__parents = list(map(lambda p: PathNode(p, True, self), self.path.parents))
        return self.__parents
    
    @property
    def subdirs(self) -> list["PathNode"]:
        return where(self.children, lambda c: c.is_dir)
    
    @property
    def dir(self) -> "PathNode":
        if self.is_dir:
            return self
        else:
            if not self.__parent:
                self.__parent = PathNode(self.path.parent, root_dir=self.__root_dir)
            return self.__parent
        
    @property
    def is_data_doc(self) -> bool:
        # TODO: define all data file types
        return self.is_file and self.ext in (".json", ".jsonc", ".yaml", ".yml", ".xml", ".ini", ".toml")
    
    def load_data_doc(self) -> tuple[dict | list | Any | None, DataFileType] | None:
        if not self.is_data_doc:
            error(f"cannot load data doc from non-data file: {self.absolute}")
            return None
        
        if not self.exists:
            error(f"cannot load data doc from non-existent file: {self.absolute}")
            return None
        
        if self.ext in (".yaml", ".yml"):
            import yaml
            try:
                with open(self.path, "r") as f:
                    return (yaml.safe_load(f), DataFileType.YAML)
            except Exception as ex:
                error(f"failed to load yaml file {self.absolute}: {ex}")
                return None
        elif self.ext in (".json", ".jsonc"):
            import json
            try:
                with open(self.path, "r") as f:
                    content = f.read()
                    # remove comments for jsonc
                    content = "\n".join([line for line in content.splitlines() if not line.strip().startswith("//")])
                    return (json.loads(content), DataFileType.JSON)
            except Exception as ex:
                error(f"failed to load json file {self.absolute}: {ex}")
                return None
        else:
            error(f"unsupported data doc file type: {self.ext}")
            return (None, DataFileType.UNKNOWN)
    
    def ensure_exists(self) -> bool:
        if not self.exists:
            if self.is_dir:
                return self.mkdir()
            elif self.is_file:
                result = self.create_file(self.name)
                if result is not None:
                    try:
                        result.close()
                    except Exception as ex:
                        error(f"failed to close file {self.absolute}: {ex}")
                return result is not None
            else:
                error(f"cannot ensure exists for path {self.absolute}, not a file or dir")
                return False
        return True
        
    def with_suffix(self, suffix: str, auto_ext_for_files = True) -> PathNode:
        if self.is_file and not suffix.startswith(".") and auto_ext_for_files:
            suffix = f".{suffix}"
        return path(self.absolute + suffix, root_dir=self.root_dir)
    
    def relative_to(self, other: PathType) -> str:
        return str(self.path.relative_to(PathNode._get_path(other)))

    # TODO: replaced with indexing operator, remove?
    def sub(self, *paths):
        return PathNode(pathlib.Path(self.dir.path, *paths))
    
    def list(self, filters: PathFilterBase | list[PathFilterBase] = None, sort: PathSort = None, ignore: list[str] = None, 
            include: list[str] = None, recursive = False, check_parent_dirs = False, on_node: Callable[[PathNode], Any] = None) -> list[PathNode]:
        if self is None or not self.exists:
            return []
        elif not self.is_dir:
            return [self]
        else:
            nodes = list(n.path for n in walk(self, filters=filters, ignore=ignore, include=include, recursive=recursive, check_parent_dirs=check_parent_dirs, on_node=on_node))

            # if filters:
            #     _nodes = []
            #     for n in nodes:
            #         if n is not None and isinstance(n, PathNode):
            #             if is_filter_include(n, filters):
            #                 _nodes.append(n)
            #     nodes = _nodes
            # if sort:
            #     nodes.sort(key=lambda n: sort.filter.value_func(n), reverse=not sort.ascending)

            return nodes
        
    def first(self, filters: PathFilter | list[PathFilter] = None, sort: PathSort = None, ignore: list[str] = None, 
            include: list[str] = None, recursive = False, check_parent_dirs = False, on_node: Callable[[PathNode], Any] = None) -> PathNode | None:
        # TODO: improve performance here if possible by not listing all nodes if not necessary
        if filters is None and sort is None and ignore is None and include is None and not recursive and not check_parent_dirs and on_node is None:
            return self.children[0] if len(self.children) > 0 else None
        elif filters is None and sort is None:
            # if no sort or filter, we can just return the first node that matches the ignore/include/recursive/check_parent_dirs/on_node criteria
            for n in self.walk(filters=filters, ignore=ignore, include=include, recursive=recursive, check_parent_dirs=check_parent_dirs, on_node=on_node):
                return n
        else:
            nodes = self.list(filters=filters, sort=sort, ignore=ignore, include=include, recursive=recursive, check_parent_dirs=check_parent_dirs, on_node=on_node)
            return nodes[0] if len(nodes) > 0 else None
    
    def walk(self, filters: PathFilter | list[PathFilter] = None, ignore: list[str] = None, include: list[str] = None, recursive = True, check_parent_dirs = False, on_node = None):
        yield from walk(self, filters=filters, ignore=ignore, include=include, recursive=recursive, check_parent_dirs=check_parent_dirs, on_node=on_node)
    
    async def walk_async(self, filters: PathFilter | list[PathFilter] = None, ignore: list[str] = None, include: list[str] = None, check_parent_dirs = False, on_node = None):
        await walk_async(self, filters=filters, ignore=ignore, include=include, check_parent_dirs=check_parent_dirs, on_node=on_node)
    
    def rolling_file_increment(self, naming_convention: RollingFileConvention = RollingFileConvention.DATE) -> "PathNode | None":
        file: PathNode = self
        
        if naming_convention == RollingFileConvention.DATE:
            today = datetime.date.today()
            current_file_name = self.name_without_ext + f"{today.year:02d}-{today.month:02d}-{today.day:02d}"
            file = path(self.parent, current_file_name + self.ext, root_dir=self.root_dir)
            if file.ensure_exists():
                return file
            else:
                error(f"failed to create rolling file with date: {current_file_name + self.ext}")
                return None
        elif naming_convention == RollingFileConvention.INCREMENT:
            i = 1
            file = path(self.parent, f"{self.name_without_ext}-{i}.{self.ext}", root_dir=self.root_dir)
            while file.exists:
                file = path(self.parent, f"{self.name_without_ext}-{i}.{self.ext}", root_dir=self.root_dir)
                i += 1
            if file.ensure_exists():
                return file
            else:
                error(f"failed to create rolling file with increment: {file.name}")
                return None
        else:
            error(f"invalid naming convention: {naming_convention}")
            return None
        
            
    def rename(self, new_name: str) -> bool:
        new_path = pathlib.Path(self.path.parent, new_name)
        if self.exists:
            os.rename(self.path, new_path)
        self.__path = new_path
        return True
            
    def print(self, path_rel: PathRel, verbose = True) -> str:
        if path_rel == PathRel.ABSOLUTE:
            return self.absolute
        elif path_rel == PathRel.RELATIVE:
            return self.relative
        elif path_rel == PathRel.NAME:
            return self.name
        else:
            error(f"invalid path_rel: {path_rel}")
            return self.absolute
        
        # return f"{self.absolute if path_rel == PathRel.ABSOLUTE else self.name}\t{self.size if verbose else ''}"

    def find_file(self, file_names: PathType | list[PathType], rel_search_paths: PathType | list[PathType] = None, 
                find_multi = False, recursive = True, max_recursion=-1) -> PathNode | list[PathNode] | None:
        files = []
        
        if isinstance(file_names, str):
            file_names = [file_names]
            
        if rel_search_paths is None:
            rel_search_paths = ["."]
        elif isinstance(rel_search_paths, str):
            rel_search_paths = [rel_search_paths]
            
        for rel_path in rel_search_paths:
            for file_name in file_names:
                rel_dir = self[rel_path]
                file = rel_dir[file_name]
                
                if file.exists:
                    if find_multi:
                        files.append(file)
                    else:
                        return file
                        
            if recursive and (max_recursion < 0 or max_recursion > 0):
                for subdir in rel_dir.subdirs:
                    result = subdir.find_file(file_name, find_multi=find_multi, recursive=recursive, max_recursion=max_recursion - 1)
                    
                    if result != None:
                        if find_multi:
                            files.extend(result)
                        else:
                            return result
                
        return files

    def mkdir(self, mode = 511, parents=True, exist_ok = True):
        if not self.exists:
            if not parents and not self.parent.exists:
                error(f"parent dir does not exist for mkdir: {self.parent.absolute}")
                return False
            
            dirs = [self] if self.is_dir else []
            next = self.parent
            while not next.exists:
                dirs.insert(0, next)
                next = next.parent
                
            for dir in dirs:
                os.mkdir(dir.path, mode)
            return True
        return exist_ok
    
    def touch(self):
        if not self.exists:
            if not self.parent.exists:
                self.parent.mkdir()
            with open(self.path, "a"):
                pass
            return self.exists
        return False

    def open(self, mode = "r"):
        if (self.__file_op()):
            if not self.exists:
                self.create_file(self.name)
            
            return open(self.path, mode)
        else:
            error(f"path {self.absolute} is not a file")
            return None
    
    def open_read(self, mode = "rt"):
        return self.open(mode)
    
    def open_write(self, mode = "wt"):
        return self.open(mode)

    def open_file(self, file_name, mode = "a") -> TextIOWrapper:
        if not self.__file_op():
            return False
        else:
            return open(path(self, file_name).absolute, mode)
        
    def create_file(self, file_name = None, mode = "w") -> TextIOWrapper:
        if self.__file_op():
            if not self.exists:
                self.mkdir()
            return open(self.absolute, mode)
        else:
            if not file_name:
                error(f"file_name required for create_file on dir: {self.absolute}")
                return None
            else:
                return open(path(self, file_name).absolute, mode)
            
    def read_text(self) -> str:
        return self.read_all()

    def read_all(self) -> str:
        if not self.__file_op():
            return False
        with open(self.path, "r") as file:
            return file.read()
    
    def read_lines(self, strip_newlines = False) -> list[str]:
        if not self.__file_op():
            return False
        with open(self.path, "r") as file:
            lines = file.readlines()
            if strip_newlines:
                lines = list(map(lambda l: l.rstrip("\n"), lines))
            return lines
        
    def replace_line(self, line_num: int, new_line: str):
        if not self.__file_op():
            return False
        if not new_line.endswith("\n"):
            new_line += "\n"
        lines = self.read_lines()
        lines[line_num] = new_line
        with open(self.path, "w") as file:
            file.writelines(lines)
        return True
    
    def write_text(self, content: str) -> int:
        return self.write(content)
        
    # overwrite file with content, cre
    def write(self, content: str) -> int:
        if not self.__file_op():
            return False
        if not self.parent.exists:
            self.parent.mkdir()
        with open(self.path, "w") as file:
            return file.write(content)
        
    def append(self, content: str) -> int:
        if not self.__file_op():
            return False
        if not self.parent.exists:
            self.parent.mkdir()
        with open(self.path, "a") as file:
            return file.write(content)
        
    def insert(self, content: str, line_index: int = 0, col_index: int = 0) -> int:
        if not self.__file_op():
            return False
        if not self.parent.exists:
            self.parent.mkdir()
        existing = self.read_all()
        ex_len = len(existing)
        
        last = 0
        for l in range(line_index):
            line_index = existing.find("\n", last)
            if line_index == -1:
                line_index = last - 1
                break
            last = line_index + 1
        
        for c in range(col_index):
            if line_index + c > ex_len or existing[line_index + c] == "\n":
                col_index = c
                break
        
        insert_index = line_index + col_index
        
        self.write(existing[:insert_index] + content + existing[insert_index:])
    
    # TODO: should clear work on dirs? instead of empty_dir?
    def clear(self, recursive: bool = False) -> bool:
        if self.exists:
            if self.is_dir:
                for child in self.children:
                    if recursive or child.is_file:
                        child.rm(recursive=recursive)
            else:
                with open(self.path, "w") as file:
                    file.write("")
        self.__children = None
        return True
    
    def save_as(self, dest: PathType, overwrite: bool = False, keep_original = True, recursive: bool = False) -> PathNode:
        dest: PathNode = path(dest)
        
        if self.is_file:
            if dest.exists and self.is_file != dest.is_file:
                error(f"src {self} and dest {dest} must both a file")
                return None
        elif self.is_dir:
            if dest.exists and self.is_dir != dest.is_dir:
                error(f"src {self} and dest {dest} must both be a dir")
                return None
        
        if self.is_dir and not recursive:
            error(f"cannot copy dir {self.absolute} without recursive flag")
            return None
        else:
            if not dest.parent.exists:
                if not dest.parent.mkdir():
                    error(f"failed to create parent dir to copy to: {dest.parent}")
            
            if self.is_file:
                # copy single file
                if dest.exists:
                    if overwrite:
                        verbose(f"removing existing file {dest}")
                        if not dest.rm(recursive):
                            error(f"failed to remove destination path: {dest}")
                            return None
                    else:
                        error(f"cannot copy to {dest.absolute}, path exists and overwrite not specified")
                        return None
                    
                verbose(f"copying file {self} to {dest}")
                shutil.copyfile(self.path, dest.path)
            elif self.is_dir:
                # copy directory recursively
                if dest.exists:
                    # merge directories
                    verbose(f"merging dir {self} with {dest}")
                    for child in self.children:
                        if recursive or child.is_file:
                            child.copy_to(dest.path, overwrite=overwrite, recursive=recursive)
                        else:
                            verbose(f"skipping child dir {child} because recursive flag not set")
                else:
                    verbose(f"copying dir {self} to {dest}")
                    shutil.copytree(self.path, dest.path, dirs_exist_ok=True)
            else:
                error(f"invalid path type: {self.absolute}, not is_file or is_dir")
                return None
            
        self.__invalidate()
        
        if not keep_original:
            self.rm(recursive=recursive)
        
        # return updated copy of dest_node
        return path(dest.path)
        
        
    # TODO: implement more options, ignore list, etc.
    def copy_to(self, dest: PathType, overwrite: bool = False, recursive: bool = False, keep_root_dir: bool = True) -> "PathNode":
        dest = path(dest)
        if dest.is_dir:
            if keep_root_dir:
                dest = path(dest, self.name)
            return self.save_as(dest, overwrite=overwrite, keep_original=True, recursive=recursive)
        else:
            return self.save_as(dest, overwrite=overwrite, keep_original=True, recursive=recursive)
        
    
    # TODO: implement more options, ignore list, etc.
    def move_to(self, dest_path: PathType, overwrite: bool = False, recursive: bool = False) -> "PathNode":
        if dest_path.is_dir:
            return self.save_as(path(dest_path, self.name), overwrite=overwrite, keep_original=False, recursive=recursive)
        else:
            return self.save_as(path(dest_path), overwrite=overwrite, keep_original=False, recursive=recursive)
    
    def rm(self, recursive: bool = False) -> bool:
        if self.exists:
            if self.is_dir:
                if recursive:
                    shutil.rmtree(self.path)
                    self.__children = None
                    return True
                else:
                    error("attempt to remove dir without recursive flag")
            else:
                os.remove(self.path)
                self.__children = None
                return True
        return False
    
    def delete(self, recursive: bool = False) -> bool:
        return self.rm(recursive=recursive)

    def __invalidate(self):
        # invalidate any cached properties when anything changes
        self.__children = None
        # TODO: what else?
    
    def __file_op(self):
        if self.exists:
            if self.is_file:
                return True
            else:
                error(f"path {self.absolute} is a dir")
                return False
        else:
            return self.ext is not None and self.ext != ""
    
    def __dir_op(self):
        if self.is_dir:
            return True
        else:
            error(f"path {self.absolute} is a file")
            return False
    
    def __delitem__(self, key):
        # TODO: allow deleting files/subdirs through this interface?
        pass

    def __getitem__(self, key) -> PathNode:
        if self.is_dir:
            if isinstance(key, str) or isinstance(key, pathlib.Path) or isinstance(key, PathNode):
                return path(self, key, root_dir=self)
            elif isinstance(key, int):
                if key < len(self.children):
                    return self.children[key]
        
        raise IndexError(f"invalid key for PathNode __getitem__: {key}")

    def __setitem__(self, key, value):
        # TODO: allow writing to files/subdirs through this interface?
        pass

    def __iter__(self):
        return self.__PathNodeIterator(self)

    def __str__(self) -> str:
        return self.print(path_rel=PathRel.ABSOLUTE)
    
    def __repr__(self) -> str:
        return self.print(path_rel=PathRel.ABSOLUTE)

    def __add__(self, other):
        if isinstance(other, str):
            return str(self) + other
        elif isinstance(other, PathType):
            return path(self, other, root_dir=self.root_dir)
        else:
            raise TypeError(f"unsupported operand type(s) for +: 'PathNode' and '{type(other).__name__}'")
        
    def __radd__(self, other):
        if isinstance(other, str):
            return other + str(self)
        elif isinstance(other, PathType):
            return path(other, self)
        else:
            raise TypeError(f"unsupported operand type(s) for +: '{type(other).__name__}' and 'PathNode'")
    


def is_yaml_file(file: PathType) -> bool:
    if not file:
        return False
    
    file = path(file)
    
    if not file.exists():
        return False

    return file.ext in ('.yaml', '.yml')

def is_json_file(file: PathType) -> bool:
    if not file:
        return False
    
    file = path(file)
    
    if not file.exists():
        return False

    return file.ext in ('.json', '.jsonc')

def detect_data_file_type(file: PathType) -> DataFileType:
    if not file:
        return DataFileType.UNKNOWN
    
    file = path(file)
    
    if not file.exists():
        return DataFileType.UNKNOWN

    if is_yaml_file(file):
        return DataFileType.YAML
    elif is_json_file(file):
        return DataFileType.JSON
    else:
        return DataFileType.UNKNOWN



def __is_ignored(ignore, path: PathNode, check_parent_dirs=False):
    if not path.is_file and not path.is_dir:
        return True
    if not path.name:
        return True
    
    if not ignore or len(ignore) == 0:
        return False
    
    if path.is_file and PATH_TYPE_FILE in ignore:
        return True
    # don't emit dirs if they are ignored as a type (PATH_TYPE_DIR), 
    # but we should still keep walking them unless they are explicitely ignored by another rule.
    # we will check for this on the outer scope
    if path.is_dir and PATH_TYPE_DIR in ignore:
        return True
    if path.absolute in ignore:
        return True
    # if path.relative in ignore:
    #     return True
    for i in ignore:
        if path.relative.startswith(i):
            return True
    if path.name in ignore:
        return True
    if path.ext in ignore:
        return True
    
    if check_parent_dirs:
        for p in path.parents:
            if p.is_dir and p.name:
                if __is_ignored(ignore, p):
                    return True
    return False

def __is_included(include, path: PathNode, check_parent_dirs=False):
    if not path.is_file and not path.is_dir:
        return False
    if not path.name:
        return False
    
    if not include or len(include) == 0:
        return True
    
    if path.is_file and PATH_TYPE_FILE in include:
        return True
    if path.is_dir and PATH_TYPE_DIR in include:
        return True
    if path.absolute in include:
        return True
    for i in include:
        if path.relative.startswith(i):
            return True
    if path.name in include:
        return True
    if path.ext in include:
        return True
    if check_parent_dirs:
        for p in path.parents:
            if p.is_dir and p.name:
                if __is_included(include, p):
                    return True
    return False

def __emit_dirs(include, ignore):
    return (is_null_or_empty(ignore) or PATH_TYPE_DIR not in ignore) and \
            (is_null_or_empty(include) or PATH_TYPE_DIR in include)
            



def path(first_node: PathType, *nodes, root_dir = None) -> PathNode:
    if first_node is None:
        return None
    
    # paths = map(lambda n: 
    #         n.path if isinstance(n, PathNode) 
    #         else (pathlib.Path(n) if isinstance(n, str) 
    #         else (n if isinstance(n, pathlib.Path) 
    #         else None)), 
    #     nodes) if (nodes and len(nodes) > 0) else None
    
    if nodes and len(nodes) > 0:
        paths = []
        for node in nodes:
            paths.append(PathNode._get_path(node))
        
        first_node = PathNode._get_path(first_node)
        # first_node = first_node.path if isinstance(first_node, PathNode) else first_node

        if first_node is None:
            return None

        if len(paths) > 0:
            return PathNode(os.path.join(first_node, *paths), root_dir=root_dir)
        else:
            return PathNode(first_node, root_dir=root_dir)

    else:
        if isinstance(first_node, PathNode):
            if root_dir:
                return PathNode(first_node.path, root_dir=root_dir)
            else:
                return first_node
        else:
            return PathNode(first_node, root_dir=root_dir)
        

def is_valid_path_str(path_str: str) -> bool:
    return PathNode.is_valid_path_str(path_str)


class WalkResult(tuple[PathNode, int, PathNode]):
    def __new__(cls, path: PathNode, depth: int, root: PathNode):
        return super(WalkResult, cls).__new__(cls, (path, depth, root))

    # TODO: remove one of the path/node properties, they are redundant
    @property
    def path(self) -> PathNode:
        return self[0]
    
    @property
    def node(self) -> PathNode:
        return self.path

    @property
    def depth(self) -> int:
        return self[1]
    
    @property
    def root(self) -> PathNode:
        return self[2]


class WalkThread(threading.Thread):
    def __init__(self, path: PathNode, root: PathNode=None, depth = 0, filters: PathFilterBase | list[PathFilterBase] = None, ignore: list[str] = None, include: list[str] = None, recursive = True, check_parent_dirs=False, on_node = None):
        self.path = path
        self.root = root
        self.depth = depth
        self.filters = filters
        self.ignore = ignore
        self.include = include
        self.recursive = recursive
        self.check_parent_dirs = check_parent_dirs
        self.on_node = on_node
        threading.Thread.__init__(self)
        
    def run(self):
        yield from __walk(self.path, self.root, self.depth, self.filters, self.ignore, self.include, self.recursive, self.check_parent_dirs, self.on_node)
        
        
def __walk(node: PathNode, root: PathNode=None, depth = 0, filters: PathFilterBase | list[PathFilterBase] = None, ignore: list[str] = None, include: list[str] = None, recursive = True, check_parent_dirs=False, on_node = None):
    # TODO: change all these functions to use PathNode instead of pathlib.Path
    pnode = None
    try:
        for p in os.listdir(node.path):
            pnode = path(node.path, p, root_dir=root.root_dir)

            if not __is_ignored(ignore, pnode, check_parent_dirs=check_parent_dirs) and __is_included(include, pnode, check_parent_dirs=check_parent_dirs) and is_filter_include(pnode, filters):
                if pnode.is_file or __emit_dirs(include, ignore):
                    # don't emit dirs if they are ignored as a type (PATH_TYPE_DIR), 
                    # but we should still keep walking them unless they are explicitely ignored by another rule
                    yield WalkResult(pnode, depth, root)
                    if on_node:
                        on_node(pnode, depth)

            if pnode.is_dir and recursive:
                thread = threading.Thread(target=__walk, args=(pnode, root, depth + 1, filters, ignore, include, recursive, check_parent_dirs, on_node))
                thread.start()
                yield from __walk(pnode, root=root, filters=filters, ignore=ignore, include=include, recursive=recursive, depth=depth + 1, on_node=on_node)
    except Exception as ex:
        print(f"EXCEPTION at node: {pnode.path if pnode else node.path}")
        traceback.print_exception(ex)

def walk(root: PathType, filters: PathFilterBase | list[PathFilterBase] = None, ignore: list[str] = None, include: list[str] = None, recursive = True, check_parent_dirs = False, on_node = None):
    if isinstance(root, PathNode):
        pnode = root
    else:
        pnode = path(root, root_dir=root)
        
    if pnode.exists:
        if __emit_dirs(include, ignore) and is_filter_include(pnode, filters):
            yield WalkResult(pnode, 0, pnode)
            if on_node:
                on_node(pnode, 0)

        if pnode.is_dir:
            yield from __walk(pnode, 
                            root=pnode,
                            filters = filters,
                            ignore = ignore,
                            include = include,
                            recursive = recursive,
                            check_parent_dirs=check_parent_dirs,
                            depth=1, 
                            on_node=on_node)
    


async def __walk_async(node: PathNode, root: PathNode, depth, filters: PathFilterBase | list[PathFilterBase] = None, ignore: list[str] = None, 
                        include: list[str] = None, check_parent_dirs = False, on_node: Callable[[PathNode, int], None] = None, 
                        group: asyncio.TaskGroup = None, tasks: list[asyncio.Task] = None):
    # TODO: change all these functions to use PathNode instead of pathlib.Path
    def __task_done(task: asyncio.Task):
        tasks.remove(task)
        # verbose(f"REMOVED TASK {task}, TASK_COUNT: {len(tasks)}")
    
    pnode = None
    try:
        for p in os.listdir(node.path):
            pnode = path(node.path, p, root_dir=root.root_dir)

            if not __is_ignored(ignore, pnode, check_parent_dirs=check_parent_dirs) and __is_included(include, pnode, check_parent_dirs=check_parent_dirs) and is_filter_include(pnode, filters):
                if pnode.is_file or __emit_dirs(include, ignore):
                    # don't emit dirs if they are ignored as a type (PATH_TYPE_DIR), 
                    # but we should still keep walking them unless they are explicitely ignored by another rule
                    on_node(pnode, depth)

            if pnode.is_dir:
                if len(tasks) < 30:
                    coro = __walk_async(pnode, root=root, filters=filters, ignore=ignore, include=include, 
                                        check_parent_dirs=check_parent_dirs, depth=depth + 1, 
                                        on_node=on_node, group=group, tasks=tasks)
                    task = group.create_task(coro)
                    task.add_done_callback(__task_done)
                    tasks.append(task)
                    # verbose(f"coros: {len(tasks)}")
                else:
                    await __walk_async(pnode, root=root, filters=filters, ignore=ignore, include=include, 
                                        check_parent_dirs=check_parent_dirs, depth=depth + 1, 
                                        on_node=on_node, group=group, tasks=tasks)
            await asyncio.sleep(0)
    except Exception as ex:
        print(f"EXCEPTION at node: {pnode.path}")
        traceback.print_exception(type(ex), ex, ex.__traceback__)
    

async def walk_async(root: PathType, filters: PathFilterBase | list[PathFilterBase] = None, ignore: list[str] = None, include: list[str] = None, 
                    check_parent_dirs = False, on_node: Callable[[PathNode, int], None] = None):
    if not on_node:
        raise Exception("on_node callback is required for async walk")
    
    if isinstance(root, PathNode):
        pnode = root
    else:
        pnode = path(root, root_dir=root)
        
    if pnode.exists:
        if __emit_dirs(include, ignore) and is_filter_include(pnode, filters):
            if on_node:
                on_node(pnode, 0)

        async with asyncio.TaskGroup() as group:
            if pnode.is_dir:
                await __walk_async(pnode, 
                                root=root,
                                filters = filters,
                                ignore = ignore,
                                include = include,
                                check_parent_dirs=check_parent_dirs,
                                depth=1, 
                                on_node=on_node,
                                group=group,
                                tasks=[])
    
    
def get_cwd() -> PathNode:
    os_cwd = pathlib.Path(os.getcwd())
    return PathNode(os_cwd)


        
def rolling_file(first_node: PathType, *nodes, naming_convention: RollingFileConvention = RollingFileConvention.DATE, root_dir = None) -> PathNode:        
    file = path(first_node, *nodes, root_dir=root_dir)
    
    if naming_convention == RollingFileConvention.DATE:
        today = datetime.date.today()
        current_file_name = file.name_without_ext + f"-{today.year:02d}-{today.month:02d}-{today.day:02d}"
        file = path(file.parent, current_file_name + file.ext, root_dir=file.root_dir)
        if file.ensure_exists():
            return file
    elif naming_convention == RollingFileConvention.INCREMENT:
        current_file_name = file.name_without_ext + f"-1"
        if file:
            file.rolling_file_increment()
            
        return file
    else:
        error(f"invalid naming convention: {naming_convention}")
        return None


def find_file(file_names: PathType | list[PathType], abs_search_paths: PathType | list[PathType], 
            find_multi = False, recursive = False) -> PathNode | list[PathNode] | None:
    files = []
    
    if isinstance(file_names, str):
        file_names = [file_names]
        
    if isinstance(abs_search_paths, str):
        abs_search_paths = [abs_search_paths]
    
    for rel_path in abs_search_paths:
        for file_name in file_names:
            file = path(rel_path, file_name)
            if file.exists:
                if find_multi:
                    files.append(file)
                else:
                    return file
            if recursive:
                result = path(rel_path).find_file(file_name, abs_search_paths, find_multi, recursive)
                
                if find_multi:
                    files.extend(result)
                elif result != None:
                    return result
                
    return files



DEFAULT_LOG_DIR = get_cwd()[".logs/py"]


class PathError(Exception):
    def __init__(self, *args, message: str = None, error_path: PathType = None, inner: Exception = None):
        path_node = path(error_path) if error_path is not None else None
        
        if args is not None and len(args) > 0:
            for arg in args:
                if isinstance(arg, Exception):
                    if inner is None:
                        inner = arg
                elif isinstance(arg, str):
                    if is_valid_path_str(arg) and (path_node is None):
                        path_node = path(arg)
                    elif is_null_or_empty(message):
                        message = arg
                elif isinstance(arg, PathType):
                    if path_node is None:
                        path_node = path(arg)

        base_args = []
        if not is_null_or_empty(message):
            base_args.append(message)
        if path_node:
            base_args.append(f"Path: {path_node}")
        if inner:
            base_args.append(f"Inner: {inner}")
        if args and len(args) > 0:
            base_args.extend(args)

        super().__init__(*base_args)
        
        self.__message = message
        self.__path = path_node
        self.__inner = inner
        
        if is_null_or_empty(self.__message):
            if path_node is not None:
                if not path_node.exists:
                    self.__message = f"Path does not exist: {path_node.absolute}"
                elif path_node.is_file:
                    self.__message = f"Path is a file, not a directory: {path_node.absolute}"
                elif path_node.is_dir:
                    self.__message = f"Path is a directory, not a file: {path_node.absolute}"
                else:
                    self.__message = f"Path is not valid: {path_node.absolute}"
            elif inner is not None:
                self.__message = f"Inner exception: {inner}"
            else:
                self.__message = "Unknown PathError occurred"
        
    @property
    def message(self) -> str:
        return self.__message if not is_null_or_empty(self.__message) else str(self)
    
    @property
    def path(self) -> PathNode | None:
        return self.__path
    
    @property
    def inner(self) -> Exception | None:
        return self.__inner


def validate_path(path_str: PathType, must_exist: bool = False, must_be_file: bool = False, must_be_dir: bool = False, raise_ex: bool = True) -> PathError | None:
    ex: PathError = None
    
    if is_null_or_empty(path_str):
        ex = PathError(message="path is null or empty", error_path=path_str)
    elif isinstance(path_str, str) and not is_valid_path_str(path_str):
        ex = PathError(message=f"invalid path string: {path_str}", error_path=path_str)
    else:
        pnode = path(path_str)
        if must_exist and not pnode.exists:
            ex = PathError(message=f"path does not exist: {path_str}", error_path=pnode)
        elif must_be_file and not pnode.is_file:
            ex = PathError(message=f"path is not a file: {path_str}", error_path=pnode)
        elif must_be_dir and not pnode.is_dir:
            ex = PathError(message=f"path is not a directory: {path_str}", error_path=pnode)

    if ex is not None and raise_ex:
        raise ex
    return ex


if __name__ == "__main__":
    print(f"CWD: {get_cwd()}")
    
    results = get_cwd().find_file("t3_config.h", find_multi=True, recursive=True, max_recursion=3)
    
    if results is not None and len(results) > 0:
        for result in results:
            print(f"found file: {result.absolute}")
    else:
        print("no files found")
    
    # for n in walk(path(get_cwd(), "t3", "src")):
    #     print(f"found node {n.path.absolute}")
        