from setuptools import setup

setup(name='beget',
version='0.1',
description='Begotten core library',
url='https://begottenmedia.com',
author='tye',
author_email='tye@begottenmedia.com',
license='MIT',
packages=['beget'],
install_requires=[
        # 'etext',
        'botocore',
        'boto3',
        'mysql-connector',
    ],
zip_safe=False)