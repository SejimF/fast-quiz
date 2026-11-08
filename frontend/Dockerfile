FROM node:22-alpine

ENV HOME=/tmp \
    npm_config_cache=/tmp/.npm \
    npm_config_update_notifier=false

WORKDIR /app
COPY docker-entrypoint.sh /usr/local/bin/frontend-entrypoint
RUN chmod +x /usr/local/bin/frontend-entrypoint

EXPOSE 5173
ENTRYPOINT ["frontend-entrypoint"]
CMD ["npm", "run", "dev", "--", "--host"]
