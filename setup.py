from setuptools import setup, find_packages

setup(
    name='openclaw-browser',
    version='0.4.0',
    description='Native browser for OpenClaw — real WKWebView with tab management and login helpers',
    author='Dave Yungoo Kim',
    license='MIT',
    packages=find_packages(),
    install_requires=[
        'pywebview>=5.1',
    ],
    python_requires='>=3.12',
    classifiers=[
        'Development Status :: 3 - Alpha',
        'Intended Audience :: Developers',
        'License :: OSI Approved :: MIT License',
        'Operating System :: MacOS',
        'Programming Language :: Python :: 3.12',
    ],
)
