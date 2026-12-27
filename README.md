# gns_api
Api for ITSS devops team

## How to upload to ebay artifactory
1. install twine by `pip install twine`.
2. clean the cache files in `dist` by `rm -rf dist`. run setup.py to output files into `dist` directory. `python setup.py sdist`.
3. upload to ebay artifactory. `twine upload --repository-url=https://artifactory.corp.ebay.com/artifactory/api/pypi/pypi-gcma dist/*`  
```shell
(venv) ➜  gns_api ✗ twine upload --repository-url=https://artifactory.corp.ebay.com/artifactory/api/pypi/pypi-gcma dist/*
/Users/yzhou22/PythonProjects/venv/lib/python3.8/site-packages/requests/__init__.py:89: RequestsDependencyWarning: urllib3 (1.26.10) or chardet (3.0.4) doesn't match a supported version!
  warnings.warn("urllib3 ({}) or chardet ({}) doesn't match a supported "
Uploading distributions to https://artifactory.corp.ebay.com/artifactory/api/pypi/pypi-gcma
Enter your username: yzhou22
Enter your password:
Uploading gns_api-1.1.8.tar.gz
100% ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ 13.1/13.1 kB • 00:01 • 19.7 MB/s
```

## How to install this lib
`pip install -i https://artifactory.corp.ebay.com/artifactory/api/pypi/PyPI/simple --no-cache-dir gns-api`

## setups environment
1. install python3.10 and virtualenv
2. create virtual environment by `virtualenv venv` and enable virtual environment by `source venv/bin/activate`
3. install development requirements `pip install -r dev_requirements.txt`
4. Please note that `pylint` is not included in the `dev_requirements.txt`. To use `pylint`, you need to install it separately: `pip install pylint`,`pip install pylint-django==2.5.2`
5. setup git hooks `pre-commit install`
6. install mypy types library, run `mypy ./`(you should config a local settings file first), and then run `mypy --install-types`
> notice: the name of virtual environment directory must be `venv`, otherwise git hooks won't work properly.
