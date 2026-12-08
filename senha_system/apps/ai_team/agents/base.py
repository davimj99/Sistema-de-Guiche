class BaseAgent:
    key = "base"
    label = "AI Team"
    system_prompt = "Responda em português, com clareza e sem inventar informações."

    def respond(self, *, provider, question, context):
        return provider.generate(
            system_prompt=self.system_prompt,
            question=question,
            context=context,
        )
