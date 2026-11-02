import os

jarvis_dir = r"c:\Users\nek\Downloads\jarvis"
cloud_file = os.path.join(jarvis_dir, "cloud_engine.py")

with open(cloud_file, "r", encoding="utf-8") as f:
    cloud_content = f.read()

old_loop_start = '''        try:
            # Step 1: Send the initial prompt with tools
            chat_completion = self.client.chat.completions.create(
                messages=messages,
                model=self.model_name,
                temperature=0.2,
                max_tokens=800,
                tools=tools,
                tool_choice="auto"
            )
            
            response_message = chat_completion.choices[0].message
            
            # Step 2: Did the AI decide to use a Tool?
            if response_message.tool_calls:'''

new_loop_start = '''        try:
            # Self-Healing Execution Loop: Allow up to 3 tool calls to auto-correct errors
            for _ in range(3):
                chat_completion = self.client.chat.completions.create(
                    messages=messages,
                    model=self.model_name,
                    temperature=0.2,
                    max_tokens=800,
                    tools=tools,
                    tool_choice="auto"
                )
                
                response_message = chat_completion.choices[0].message
                
                if not response_message.tool_calls:
                    break # Reached final conversational answer
                
                import json'''

cloud_content = cloud_content.replace(old_loop_start, new_loop_start)


# Now fix the end of the tool loop where it does Step 4.
old_step_4 = '''                # Step 4: Generate the final conversational answer
                if stream:
                    final_completion = self.client.chat.completions.create(stream=True, 
                        messages=messages,
                        model=self.model_name,
                        temperature=0.7,
                        max_tokens=800
                    )
                    def stream_generator():
                        full_text = ""
                        for chunk in final_completion:
                            if chunk.choices[0].delta.content:
                                txt = chunk.choices[0].delta.content
                                full_text += txt
                                yield txt
                        self.chat_history.append({"role": "user", "content": prompt})
                        self.chat_history.append({"role": "assistant", "content": full_text})
                        self.save_memory()
                    return stream_generator()
                else:
                    final_completion = self.client.chat.completions.create(stream=False, 
                        messages=messages,
                        model=self.model_name,
                        temperature=0.7,
                        max_tokens=800
                    )
                    final_response = final_completion.choices[0].message.content
                    self.chat_history.append({"role": "user", "content": prompt})
                    self.chat_history.append({"role": "assistant", "content": final_response})
                    self.save_memory()
                    return final_response
                
            # If no tools were called
            if stream:'''

new_step_4 = '''            # End of Tool Loop
            # If no tools were called (or loop finished), response_message holds the final answer
            if stream:'''

cloud_content = cloud_content.replace(old_step_4, new_step_4)


with open(cloud_file, "w", encoding="utf-8") as f:
    f.write(cloud_content)

print("cloud_engine.py patched successfully.")
