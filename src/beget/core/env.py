



from math import nan
import dotenv



class EnvConfig(dotenv.Dotenv):
    def __init__(self, path=None):
        if path:
            super().__init__(path)
    
    def has_key(self, key: str):
        return False
    
    def get_str(self, key: str, default: str | None = None):
        return default
    
    def get_enum(self, key: str, enum_type, default = None):
        return default
    
    def get_int(self, key: str, default: int = -1):
        return default
    
    def get_bool(self, key: str, default: bool | None = None):
        return default

    def get_float(self, key: str, default: float = nan):
        return default
        
    # def get_file(self, key: str, default: PathType = None):
    #     try:
    #         val = self.get(key)
    #         if val:
    #             return path(val)
    #         return path(default)
    #     except Exception:
    #         return path(default)


env_config: EnvConfig = EnvConfig()

def set_env(env_cfg: EnvConfig):
    global env_config
    env_config = env_cfg
    
def get_env():
    return env_config