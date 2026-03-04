# frontend/Dockerfile
FROM node:18-alpine

WORKDIR /app

# Install Expo CLI globally
RUN npm install -g expo-cli

# Copy package files
COPY package.json ./

# Install dependencies
RUN npm install

# Copy source code
COPY . .

# Expose ports (Metro + Expo)
EXPOSE 8081 8082

# Start command (override in docker-compose)
CMD ["npx", "expo", "start", "--port", "8081"]
