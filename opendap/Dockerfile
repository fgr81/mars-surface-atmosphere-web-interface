# SPDX-License-Identifier: GPL-3.0-or-later
# Apache reverse proxy in front of Hyrax (OPeNDAP), speaking AJP.
FROM ubuntu:22.04
ARG DEBIAN_FRONTEND=noninteractive
ARG OPENDAP_HOST=localhost
ENV OPENDAP_HOST=${OPENDAP_HOST}

RUN apt-get update \
 && apt-get install -y --no-install-recommends apache2 gettext-base \
 && rm -rf /var/lib/apt/lists/*

RUN a2dissite 000-default && rm -f /etc/apache2/sites-available/*.conf

COPY conf/site.conf.template /etc/apache2/sites-available/
RUN envsubst '${OPENDAP_HOST}' < /etc/apache2/sites-available/site.conf.template \
      > /etc/apache2/sites-available/site.conf \
 && a2ensite site

COPY conf/hyrax.conf /etc/apache2/conf-available/
RUN a2enconf hyrax && a2enmod proxy proxy_ajp

EXPOSE 80
CMD ["apachectl", "-D", "FOREGROUND"]
