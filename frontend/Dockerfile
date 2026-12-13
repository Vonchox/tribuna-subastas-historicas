FROM nginx:1.28-alpine

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY index.html login.html /usr/share/nginx/html/
COPY estilos.css login.css app.js login.js sesion.js /usr/share/nginx/html/estaticos/
COPY imagenes/ /usr/share/nginx/html/estaticos/imagenes/
