FROM python:3.11

COPY /app /app
WORKDIR /app
RUN python -m pip install --upgrade pip
RUN python -m pip install -r requirements.txt

# Patch flask-restful-swagger for Python 3.11+ compatibility
RUN python -c "import flask_restful_swagger.swagger as s; content = open(s.__file__.replace('.pyc', '.py')).read(); content = content.replace('getargspec', 'getfullargspec'); open(s.__file__.replace('.pyc', '.py'), 'w').write(content)"

EXPOSE 443
EXPOSE 80
CMD ["python", "-m", "sbin.api-server"]

