FROM node:18-alpine

ENV TMPDIR=/tmp
ENV TEMP=/tmp

WORKDIR /app
COPY package.json yarn.lock ./
RUN yarn install --frozen-lockfile
COPY . .
RUN yarn build
RUN yarn global add serve
EXPOSE 3000
CMD ["serve", "-s", "dist", "-l", "3000"]

