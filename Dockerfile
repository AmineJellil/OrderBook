FROM python:3.11

COPY /app /app
WORKDIR /app
RUN python -m pip install --upgrade pip
RUN python -m pip install -r requirements.txt
EXPOSE 443
EXPOSE 80
ENTRYPOINT ["./wrapper.sh"]

