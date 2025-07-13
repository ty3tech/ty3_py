from os import curdir
from .fs import *
from .log import *
from .linq import *


INDENT_STR = "    "


DECL_NONE = 0
DECL_STATIC = 1
DECL_CONST = 2
DECL_EXTERN = 4
DECL_INLINE = 8


class CGObj:
    def __init__(self, comment: str = None):
        self.comment = comment
        
class CGType:
    def __init__(self, name: str, is_ptr: bool):
        self.name = name
        self.is_ptr = is_ptr
        
class CGArg(CGObj):
    def __init__(self, type: CGType, name: str, comment: str = None):
        super().__init__(comment)
        self.type = type
        self.name = name
            
class CGDef:
    def __init__(self, indent: int):
        self.lines: list[str] = []
        self.indent = indent
        
    def is_multiline(self):
        return self.lines is not None and len(self.lines) > 1
    
    def write_line(self, line: str):
        if line.endswith("\n"):
            line = line[:-2]
        self.lines.append(line)
        self.value = None
        
    def set_value(self, val: str):
        self.value = val
        self.lines = None
        
    def print(self, gen: "CodeGen"):
        if self.is_multiline:
            gen.write_lines(self.lines)
        elif self.value:
            gen.write_line(self.value)
        elif len(self.lines) == 1:
            gen.write_line(self.lines[0])
        else:
            # TODO: ?
            gen.write_line()
        
class CGDecl(CGObj):
    def __init__(self, type: CGType, name: str, decl_flags = DECL_NONE, body: CGDef = None, comment: str = None):
        super().__init__(comment)
        self.type = type
        self.name = name
        self.decl_flags = decl_flags
        self.body = body
        
    @property
    def has_body(self):
        return self.body is not None
        
    def has_decl_flag(self, flag: int):
        return self.decl_flags & flag > 0
    
    def is_static(self):
        return self.has_decl_flag(DECL_STATIC)
    
    def is_const(self):
        return self.has_decl_flag(DECL_CONST)
    
    def is_inline(self):
        return self.has_decl_flag(DECL_INLINE)

    
class CGFunc(CGDecl):
    def __init__(self, return_type: CGType, name: str, args: list[CGArg] = [], 
                 decl_flags: int = DECL_NONE, body: CGDef = None, comment: str = None):
        super().__init__(return_type, name, decl_flags, body, comment)
        self.args = args
    
    @property
    def return_type(self):
        return self.type
    
    def add_arg(self, type: CGType, name: str):
        self.args.append(CGArg(type, name))
        
class CGField(CGDecl):
    def __init__(self, type: CGType, name: str, decl_flags = DECL_NONE, body: CGDef = None, pfunc: CGFunc = None, comment: str = None):
        super().__init__(type, name, decl_flags, body, comment)
        self.pfunc = pfunc

class CGStruct(CGObj):
    def __init__(self, name: str, typedef: bool = True, fields: list[CGField] = [], comment: str = None):
        super().__init__(comment)
        self.name = name
        self.typedef = typedef
        self.fields = fields

    def add_field(self, type: CGType, name: str, is_func: bool = False):
        self.fields.append(CGField(type, name, is_func))

class CGDefine:
    def __init__(self, name: str, val: str = None, func: CGFunc = None):
        self.name = name
        self.value = val
        self.func = func
        
        
def __type(type: CGType):
        return f"{type.name}{' *' if type.is_ptr else ''}"
    
def __arg(arg: CGArg):
    return f"{__type(arg.type)} {arg.name}"

def __args(args: list[CGArg]):
    return ", ".join(map(lambda a: __arg(a), args))

def __has_flag(flags: int, flag: int):
    return flags & flag > 0


TEMPLATE_NONE = 0
TEMPLATE_TOUPPER = 1
TEMPLATE_TOLOWER = 2


class TemplateField:
    def __init__(self, name: str, line: int, col_start: int, col_end: int, flags: int = TEMPLATE_NONE):
        self.name = name
        self.line = line
        self.col_start = col_start
        self.col_end = col_end
        self.flags = flags
    
    
def __parse_template_token(line: str, row: int, col: int):
    flags = TEMPLATE_NONE
    name = None
    for i in range(col, len(line)):
        if line[i] == "^":
            flags |= TEMPLATE_TOUPPER
        elif line[i] == "_":
            flags |= TEMPLATE_TOLOWER
        elif line[i] == "]" and line[i + 1] == "~":
            name = line[:i]
            token = TemplateField(name, row, col, i + 1, flags)
            return token
        else:
            name += line[i]
        
    return None


class FileTemplate:
    def __init__(self, file: PathNode | str = None):
        self.file = path(file)
        self.__fields: list[TemplateField] = []
        self.__template = self.file.read_all() if file else ""
        
    def __parse_template(self):
        lines = self.__template.splitlines()
        cur_token: TemplateField = None
        for i in range(len(lines)):
            line = lines[i]
            
            for j in range(len(line)):
                if cur_token is not None:
                    if j < cur_token.col_end:
                        continue
                    elif j == cur_token.col_end:
                        cur_token = None
                else:
                    if line[j] == "~" and line[j + 1] == "[":
                        cur_token = __parse_template_token(line, i, j)
                        
                        if cur_token is not None:
                            self.__fields.append(cur_token)
                        else:
                            error(f"failed to parse token at line={i}, col=")
                        name = __parse_template_token(line[j + 1:])
                        
                        flags = TEMPLATE_NONE
                        for k in range(j+1, len(line)):
                            if line[k] == "}":
                                self.__fields.append(TemplateField(name, i, j, flags))
                                break
                            elif line[k] == ":":
                                flags = TEMPLATE_TOUPPER
                            elif line[k] == ";":
                                flags = TEMPLATE_TOLOWER
                            else:
                                name += line[k]
        
    def load_file(self, file: PathNode | str):
        self.file = path(file)
        self.__template = self.file.read_all()
        return self

    def load(self, template: str):
        self.__template = template
        return self
        
    def replace(self, template_field: str, value: str):
        self.__template = self.__template.replace(template_field, value)
        return self
    
    def save(self):
        if self.file:
            self.file.write_all(self.__template)
        else:
            error("No file to save to")
        return self
    
    def save_as(self, file: PathNode | str):
        self.file = path(file)
        return self.save()
    
    def clear(self):
        self.__template = ""
        return self
    
    def __str__(self):
        return self.__template


class FileGen:
    def __init__(self, file: PathNode | str = None):
        self.file = path(file)
        self.indent = 0
        self.line = 0
        self.column = 0
        self.__lines: list[str] = file.read_lines() if file else []
    
    @property        
    def __indentation(self):
        return INDENT_STR * self.indent
        
    def indent_by(self, amt: int):
        self.indent += amt
        return self
        
    def indent_to(self, amt: int):
        self.indent = amt
        return self
        
    def write(self, text: str):
        lines = text.splitlines(True)
        if len(lines) > 0:
            cur_line = self.__lines[self.line]
            if self.column > len(cur_line):
                self.column = len(cur_line)
            self.__lines[self.line] = f"{cur_line[0:self.column]}{lines[0]}"
            for i in range(1, len(lines)):
                self.__lines.insert(self.line)
                self.line += 1
        return self
    
    def write_line(self, text: str = None):
        if not text or text.endswith("\n"):
            text += "\n"
        self.write(f"{self.__indentation}{text}")
        self.column = 0
        return self

    def write_lines(self, lines: list[str]):
        for line in lines:
            self.write_line(line)
        return self
    
    def template_replace(self, template_field: str, value: str):
        for i in range(len(self.__lines)):
            self.__lines[i] = self.__lines[i].replace(template_field, value)
    
    def save(self):
        if self.file:
            self.file.write_all("".join(self.__lines))
        else:
            error("No file to save to")
        return self
    
    def save_as(self, file: PathNode | str):
        self.file = path(file)
        return self.save()
    
    def clear(self):
        self.__lines = []
        self.line = 0
        self.column = 0
        return self
    

class CodeGen(FileGen):
    def __init__(self, file: PathNode | str = None):
        super().__init__(file)
        
    def comment(self, msg: str):
        if msg:
            self.write_line(f"// {msg}")
        return self
        
    def type(self, val: CGType):
        self.write(__type(val))
        return self
        
    def arg(self, val: CGArg):
        self.write(__arg(val))
        return self
        
    def args(self, val: list[CGArg]):
        self.write((__args(val)))
        return self
    
    def decl(self, decl_flags: int):
        if (__has_flag(decl_flags, DECL_EXTERN)):
            self.write("extern ")
        if (__has_flag(decl_flags, DECL_STATIC)):
            self.write("static ")
        if (__has_flag(decl_flags, DECL_INLINE)):
            self.write("inline ")
        if (__has_flag(decl_flags, DECL_CONST)):
            self.write("const ")
            
    def body(self, body: CGDef):
        body.print(self)
    
    def func(self, val: CGFunc):
        self.decl(val.decl_flags)
        self.write(__type(val.return_type))
        self.write(f"{val.name}(")
        self.write(__args(val.args))
        self.write(")")
        if val.has_body:
            self.write(" {")
            self.body(val.body)
        else:
            self.write(";")
            self.write_line()
    
    def field(self, val: CGField):
        self.decl(val.decl_flags)
        self.write(__type(val.type))
        self.write(val.name)
        if val.has_body:
            self.write(f" = {val.body};")
        else:
            self.write(";")
        self.write_line()
        
    def struct(self, val: CGStruct):
        if val.comment:
            self.comment(val.comment)
        self.write_line(f"{'typedef ' if val.typedef else ''} struct __{val.name} {{")
        self.indent_by(1)
        for field in val.fields:
            if field.pfunc is not None:
                self.write_line(f"{__type(field.pfunc.return_type)}(*{field.name})({field.pfunc.args});")
            else:
                self.write_line(f"{field.type} {field.name};")
        
        self.indent_by(-1)
        if val.typedef:
            self.write_line(f"}} {val.name}_t;")
        else:
            self.write_line(f"}};")

        return self
    
    def define(self, val: CGDefine):
        if val.func:
            # TODO: macro functions
            pass
        elif val.value:
            self.write_line(f"#define {val.value}")
        else:
            self.write_line(f"#define {val.name}")
            
    def include(self, val: str):
        self.write_line(f"#include \"{val}\"")
        
    
        
        