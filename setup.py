from setuptools import setup, find_packages

setup(
    name='openclaw-browser',
    version='0.1.0',
    description='Native browser plugin for OpenClaw using pywebview (macOS)',
    author='Dave Yungoo Kim',
    license='MIT',
    packages=find_packages(),
    install_requires=[
        'pywebview>=5.1',
        'pyzmq>=25.1',
        'requests>=2.31',
    ],
    python_requires='>=3.12',
    entry_points={
        'console_scripts': [
            'native-browser=src.cli_wrapper:main',
        ],
    },
    classifiers=[
        'Development Status :: 3 - Alpha',
        'Intended Audience :: Developers',
        'License :: OSI Approved :: MIT License',
        'Operating System :: MacOS',
        'Programming Language :: Python :: 3.12',
    ],
)
