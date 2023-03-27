from setuptools import setup, find_packages, find_namespace_packages

setup(name='beget',
version='0.1',
description='Begotten core library',
url='https://begottenmedia.com',
author='tye',
author_email='tye@begottenmedia.com',
license='MIT',
packages=find_namespace_packages('beget.*'),
# packages=find_packages(),
package_dir={"":"src"},
# packages=['beget'],
install_requires=[
        # 'etext',
        'botocore',
        'boto3',
        'mysql-connector',
    ],
zip_safe=False)