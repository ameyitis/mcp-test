FROM node:20-alpine

WORKDIR /app

COPY package.json package-lock.json* /app/
RUN npm install

COPY . /app

ENV NEXT_TELEMETRY_DISABLED=1

CMD ["npm", "run", "dev"]
