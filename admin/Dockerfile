FROM composer:2 AS vendor
WORKDIR /app
COPY composer.json composer.lock ./
RUN composer install --no-dev --no-scripts --no-interaction --prefer-dist --optimize-autoloader --ignore-platform-reqs

FROM php:8.4-cli
RUN apt-get update && apt-get install -y --no-install-recommends libzip-dev libpng-dev \
    && docker-php-ext-install pdo_mysql zip gd && rm -rf /var/lib/apt/lists/*
WORKDIR /srv/admin
COPY . .
COPY --from=vendor /app/vendor ./vendor
RUN php artisan package:discover --ansi && useradd --create-home app && chown -R app storage bootstrap/cache
USER app
ENV TZ=Asia/Seoul
EXPOSE 8000
CMD ["sh", "-c", "php artisan config:cache && php artisan view:cache && php artisan serve --host=0.0.0.0 --port=8000"]
