
# 1. Use an official Node.js "environment"
FROM node:18-slim

WORKDIR /app

# 2. Install your React libraries
COPY package*.json ./
RUN npm install

# 3. Copy your React code
COPY . .

# 4. Open the port for Vite
EXPOSE 5173

# 5. Start the React app
CMD ["npm", "run", "dev", "--", "--host"]