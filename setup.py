from setuptools import setup, find_packages, find_namespace_packages

setup(name='ty3',
version='0.1',
description='ty3 core library',
url='https://begottenmedia.com',
author='tye',
author_email='tye@begottenmedia.com',
license='MIT',
# packages=["ty3"],
# package_dir={"ty3":"src"},
packages=find_namespace_packages(where='src'),
# packages=find_packages(where="src"),
package_dir={"":"src"},
install_requires=[
    "pathvalidate",
],
zip_safe=False)