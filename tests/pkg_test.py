import pkgutil
import beget

package = beget
for importer, modname, ispkg in pkgutil.iter_modules(package.__path__):
    print(f"Found submodule {modname} (is a package: {ispkg})")