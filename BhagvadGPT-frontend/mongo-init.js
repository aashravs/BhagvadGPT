// MongoDB initialization script
// Creates the LibreChat database user on first container startup.
// Credentials are injected via environment variables from docker-compose.

db = db.getSiblingDB(process.env.MONGO_INITDB_DATABASE || 'LibreChat');

db.createUser({
  user: process.env.MONGO_USER || 'librechat',
  pwd: process.env.MONGO_PASSWORD || 'changeme_librechat_password',
  roles: [
    {
      role: 'readWrite',
      db: process.env.MONGO_INITDB_DATABASE || 'LibreChat',
    },
  ],
});

print('✅ MongoDB user created for LibreChat database');
