# Tech Stack

## Reference application (existing facts)

- Language/runtime: JavaScript, Node.js.
- HTTP framework: Express 4.18.2.
- View engine: EJS 3.1.9.
- Session: express-session 1.18.1.
- Database: MongoDB driver 6.4.0.
- File upload: Multer 1.4.5-lts.1.
- HTTP client: Axios 1.6.0.
- Environment/config: dotenv 16.4.5.
- Entry point: `src/server.js`; start script `node src/server.js`.
- No test or build framework is declared in `package.json`.
- The package description identifies the application as deliberately vulnerable; source findings are evidence only and must not be copied.

## Migration blockers

- MongoDB wire/API conventions are not a target dependency and must not be preserved as implementation assumptions.
- Express session middleware and route middleware require an idiom shift to Django session authentication and DRF permissions.
- Public Express static serving of `/uploads` is incompatible with secure private/authorized file serving and must be replaced.
- The source has no test framework; validation evidence must be produced in the Django target.
