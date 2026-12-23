from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

User = get_user_model()

DEMO_PROFILES = [
    # Candidates (10)
    {
        'username': 'aarav_sharma',
        'email': 'aarav.sharma@demo.skillproof.dev',
        'full_name': 'Aarav Sharma',
        'role': 'candidate',
        'headline': 'Full-Stack Developer · Django, React & PostgreSQL',
        'location': 'Bengaluru, India',
        'company_name': 'Independent Builder',
        'bio': 'Building scalable web apps with Python, Django REST, and TypeScript.',
        'github_url': 'https://github.com/aarav-sharma-dev',
        'linkedin_url': 'https://linkedin.com/in/aarav-sharma-dev',
    },
    {
        'username': 'priya_nair',
        'email': 'priya.nair@demo.skillproof.dev',
        'full_name': 'Priya Nair',
        'role': 'candidate',
        'headline': 'Frontend Engineer · React 19, Next.js & Design Systems',
        'location': 'Mumbai, India',
        'company_name': 'PixelCraft Labs',
        'bio': 'Obsessed with clean UI, accessibility, and silky 60fps interactions.',
        'github_url': 'https://github.com/priyanair-ui',
        'linkedin_url': 'https://linkedin.com/in/priyanair-ui',
    },
    {
        'username': 'rohan_verma',
        'email': 'rohan.verma@demo.skillproof.dev',
        'full_name': 'Rohan Verma',
        'role': 'candidate',
        'headline': 'Backend & Cloud Engineer · Python, FastAPI & AWS',
        'location': 'Pune, India',
        'company_name': 'CloudStack India',
        'bio': 'Designing resilient distributed APIs and low-latency data pipelines.',
        'github_url': 'https://github.com/rohanverma-cloud',
    },
    {
        'username': 'ananya_iyer',
        'email': 'ananya.iyer@demo.skillproof.dev',
        'full_name': 'Ananya Iyer',
        'role': 'candidate',
        'headline': 'AI / ML Engineer · LLMs, RAG & Python',
        'location': 'Hyderabad, India',
        'company_name': 'NeuralGrid',
        'bio': 'Turning research papers into reliable production AI systems.',
        'github_url': 'https://github.com/ananya-ml',
    },
    {
        'username': 'kabir_mehta',
        'email': 'kabir.mehta@demo.skillproof.dev',
        'full_name': 'Kabir Mehta',
        'role': 'candidate',
        'headline': 'DevOps & SRE · Docker, Kubernetes & Terraform',
        'location': 'Gurugram, India',
        'company_name': 'InfraPulse',
        'bio': 'Automating deployments, observability, and zero-downtime releases.',
        'github_url': 'https://github.com/kabirmehta-ops',
    },
    {
        'username': 'sneha_patel',
        'email': 'sneha.patel@demo.skillproof.dev',
        'full_name': 'Sneha Patel',
        'role': 'candidate',
        'headline': 'Mobile Engineer · React Native & Flutter',
        'location': 'Ahmedabad, India',
        'company_name': 'AppOrbit',
        'bio': 'Shipping fast, cross-platform mobile apps used by 100k+ users.',
        'github_url': 'https://github.com/sneha-mobile',
    },
    {
        'username': 'vikram_reddy',
        'email': 'vikram.reddy@demo.skillproof.dev',
        'full_name': 'Vikram Reddy',
        'role': 'candidate',
        'headline': 'Data Engineer · SQL, Spark & Airflow',
        'location': 'Chennai, India',
        'company_name': 'DataForge',
        'bio': 'Building clean analytics warehouses and real-time ETL workflows.',
    },
    {
        'username': 'meera_kapoor',
        'email': 'meera.kapoor@demo.skillproof.dev',
        'full_name': 'Meera Kapoor',
        'role': 'candidate',
        'headline': 'Product Designer · UI/UX, Figma & Prototyping',
        'location': 'New Delhi, India',
        'company_name': 'Studio K',
        'bio': 'Crafting simple, minimal interfaces that solve real user problems.',
    },
    {
        'username': 'arjun_desai',
        'email': 'arjun.desai@demo.skillproof.dev',
        'full_name': 'Arjun Desai',
        'role': 'candidate',
        'headline': 'Cybersecurity Analyst · AppSec & Penetration Testing',
        'location': 'Bengaluru, India',
        'company_name': 'ShieldWorks',
        'bio': 'Securing REST APIs, OAuth flows, and cloud infrastructure.',
    },
    {
        'username': 'ishita_gupta',
        'email': 'ishita.gupta@demo.skillproof.dev',
        'full_name': 'Ishita Gupta',
        'role': 'candidate',
        'headline': 'Software Engineer · Node.js, TypeScript & GraphQL',
        'location': 'Noida, India',
        'company_name': 'ByteBridge',
        'bio': 'Passionate about developer experience, testing, and clean code.',
    },
    # Recruiters (5)
    {
        'username': 'rahul_khanna',
        'email': 'rahul.khanna@demo.skillproof.dev',
        'full_name': 'Rahul Khanna',
        'role': 'recruiter',
        'headline': 'Engineering Lead · Hiring Full-Stack Engineers',
        'location': 'Bengaluru, India',
        'company_name': 'RazorScale Technologies',
        'bio': 'Hiring skill-verified builders who love shipping fast.',
    },
    {
        'username': 'neha_malhotra',
        'email': 'neha.malhotra@demo.skillproof.dev',
        'full_name': 'Neha Malhotra',
        'role': 'recruiter',
        'headline': 'Technical Recruiter · Cloud & AI Teams',
        'location': 'Mumbai, India',
        'company_name': 'FinBridge Systems',
        'bio': 'Connecting top verified engineers with high-growth fintech teams.',
    },
    {
        'username': 'siddharth_joshi',
        'email': 'siddharth.joshi@demo.skillproof.dev',
        'full_name': 'Siddharth Joshi',
        'role': 'recruiter',
        'headline': 'Talent Partner · Product & Frontend',
        'location': 'Pune, India',
        'company_name': 'ZetaFlow Labs',
        'bio': 'Always looking for sharp React and UI/UX talent.',
    },
    {
        'username': 'divya_menon',
        'email': 'divya.menon@demo.skillproof.dev',
        'full_name': 'Divya Menon',
        'role': 'recruiter',
        'headline': 'Head of People · Remote-First SaaS',
        'location': 'Hyderabad, India',
        'company_name': 'NovaCloud AI',
        'bio': 'Building inclusive, high-trust remote engineering teams.',
    },
    {
        'username': 'karan_bhatia',
        'email': 'karan.bhatia@demo.skillproof.dev',
        'full_name': 'Karan Bhatia',
        'role': 'recruiter',
        'headline': 'Senior Tech Recruiter · Backend & DevOps',
        'location': 'Gurugram, India',
        'company_name': 'ScaleOps Inc.',
        'bio': 'Skip resume fluff — show us what you can build.',
    },
]

TEST_USERNAMES = ['u_faa303', 'mig_test_raw_uniq', 'mig_test_raw']


class Command(BaseCommand):
    help = 'Seed 15 realistic demo candidate/recruiter profiles and remove leftover test accounts.'

    def handle(self, *args, **options):
        removed, _ = User.objects.filter(username__in=TEST_USERNAMES).delete()
        if removed:
            self.stdout.write(f"Removed {removed} leftover test account record(s).")

        created_count = 0
        for data in DEMO_PROFILES:
            user, created = User.objects.get_or_create(
                username=data['username'],
                defaults={
                    'email': data['email'],
                    'full_name': data['full_name'],
                    'role': data['role'],
                    'headline': data.get('headline', ''),
                    'location': data.get('location', ''),
                    'company_name': data.get('company_name', ''),
                    'bio': data.get('bio', ''),
                    'github_url': data.get('github_url'),
                    'linkedin_url': data.get('linkedin_url'),
                    'is_verified': True,
                },
            )
            if created:
                user.set_unusable_password()
                user.save(update_fields=['password'])
                created_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Done! Created {created_count} demo profile(s). Total users in DB: {User.objects.count()}"
            )
        )
