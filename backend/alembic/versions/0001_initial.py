from alembic import op
import sqlalchemy as sa
revision='0001'
down_revision=None
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('users',sa.Column('id',sa.Integer(),primary_key=True),sa.Column('login',sa.String(32),nullable=False),sa.Column('password_hash',sa.String(255),nullable=False),sa.Column('created_at',sa.DateTime(timezone=True),nullable=False),sa.Column('clearance',sa.String(16),nullable=False,server_default='public'),sa.CheckConstraint("clearance in ('public','internal','confidential','secret')"))
    op.create_index('ix_users_login','users',['login'],unique=True)
    resources=op.create_table('resources',sa.Column('id',sa.Integer(),primary_key=True),sa.Column('title',sa.String(100),nullable=False),sa.Column('classification',sa.String(16),nullable=False),sa.Column('content',sa.Text(),nullable=False),sa.CheckConstraint("classification in ('public','internal','confidential','secret')"))
    op.bulk_insert(resources,[{'title':title,'classification':level,'content':content} for title,level,content in [('Открытая справка','public','Общедоступная информация о системе.'),('Внутренний регламент','internal','Внутренние правила организации.'),('Конфиденциальный отчёт','confidential','Учебный конфиденциальный отчёт.'),('Секретный документ','secret','Учебная секретная информация.')]])
def downgrade():
    op.drop_table('resources'); op.drop_index('ix_users_login',table_name='users'); op.drop_table('users')
