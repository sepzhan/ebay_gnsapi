FROM ociocorpcommsnpregistry.azurecr.io/baseimage/python:3.8.5-buster-patch
WORKDIR /app
ADD . /app
RUN pip install -Ur requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
RUN python setup.py install