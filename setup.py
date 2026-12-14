"""Setup script for autolog."""

from setuptools import setup, find_packages

setup(
    name="autolog",
    version="0.1.0",
    description="Structured logging with auto-capture decorators",
    long_description=open("README.md", encoding="utf-8").read(),
    long_description_content_type="text/markdown",
    author="OpenClaw",
    license="MIT",
    python_requires=">=3.9",
    packages=find_packages(),
    install_requires=[
        "structlog>=23.1.0",
    ],
    extras_require={
        "fastapi": ["fastapi>=0.100.0", "uvicorn>=0.20.0"],
        "flask": ["flask>=2.0.0"],
        "dev": [
            "pytest>=7.0",
            "pytest-asyncio>=0.21",
            "ruff>=0.1.0",
            "mypy>=1.0",
        ],
    },
    entry_points={
        "console_scripts": [
            "autolog-demo=autolog.__main__:main",
        ],
    },
    classifiers=[
        "Development Status :: 3 - Alpha",
        "Intended Audience :: Developers",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "Programming Language :: Python :: 3.13",
        "Topic :: System :: Logging",
        "Typing :: Typed",
    ],
)
