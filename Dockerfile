FROM python:3.11

WORKDIR /app
RUN python -m pip install --upgrade pip

# Copy only requirements first for caching
COPY /app/requirements.txt /app/requirements.txt
RUN python -m pip install -r requirements.txt

# Copy rest of app code
COPY /app /app

# Patch flask-restful-swagger for Python 3.11+ compatibility
RUN python -c "import flask_restful_swagger.swagger as s; content = open(s.__file__.replace('.pyc', '.py')).read(); content = content.replace('getargspec', 'getfullargspec'); open(s.__file__.replace('.pyc', '.py'), 'w').write(content)"

EXPOSE 443
EXPOSE 80
CMD ["python", "-m", "sbin.api-server"]

