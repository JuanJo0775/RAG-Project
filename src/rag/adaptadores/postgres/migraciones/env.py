from alembic import context

context.configure(connection=context.config.attributes["conexion"])
with context.begin_transaction():
    context.run_migrations()
