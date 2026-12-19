FROM nginx:alpine
ARG VERSION
RUN printf '%s\n' "$VERSION" > /usr/share/nginx/html/index.html
