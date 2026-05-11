import React from 'react';
import { Link } from 'react-router-dom';
import { ArrowLeft } from 'lucide-react';

export default function TermsOfServicePage() {
  return (
    <div className="h-screen overflow-y-auto bg-[#050505] text-white">
      {/* Navigation */}
      <nav className="border-b border-white/5">
        <div className="max-w-5xl mx-auto px-6 py-4">
          <Link to="/" className="inline-flex items-center gap-2 text-white/50 hover:text-white transition-colors text-sm">
            <ArrowLeft className="w-4 h-4" />
            <span>Back to Home</span>
          </Link>
        </div>
      </nav>

      <main className="max-w-5xl mx-auto px-6 py-16 text-gray-300">
        <h1 className="text-4xl font-bold mb-4 text-white">UseIt Terms of Use</h1>
        <p className="text-sm text-gray-400 mb-12">Effective Date: August 23, 2025</p>

        <div className="space-y-6 text-[15px] leading-relaxed">
          <p>
            Welcome to UseIt! These Terms of Use ("Terms") govern your access to and use of the websites, services, and applications (collectively, the "Service") provided by UseIt ("UseIt," "we," "us," or "our").
          </p>
          <p>
            Please read these Terms carefully. By accessing or using our Service, you agree to be bound by these Terms and by our <Link to="/privacy-policy" className="text-orange-500 hover:underline">Privacy Policy</Link>, which is incorporated by reference into these Terms. If you do not agree to these Terms, you may not access or use our Service.
          </p>

          <h2 className="text-xl font-bold pt-8 text-white">1. The Service</h2>
          <p>
            UseIt provides an AI-powered service that helps you automate tasks. The Service works by analyzing screen recordings, screenshots, and other data you provide ("User Content") to generate and execute automated workflows. You are solely responsible for the workflows you create and the actions they perform.
          </p>

          <h2 className="text-xl font-bold pt-8 text-white">2. Eligibility and Accounts</h2>
          <p>
            You must be at least 18 years of age to use the Service. By agreeing to these Terms, you represent and warrant to us that you are at least 18 years old.
          </p>
          <p>
            To access most features of the Service, you must register for an account. When you register, you agree to provide us with accurate and complete information. You are solely responsible for maintaining the confidentiality of your account and password and for all activities that occur under your account. You agree to notify us immediately of any unauthorized use of your account.
          </p>

          <h2 className="text-xl font-bold pt-8 text-white">3. License to Use the Service</h2>
          <p>
            Subject to your compliance with these Terms, we grant you a limited, non-exclusive, non-transferable, non-sublicensable, and revocable license to access and use the Service for your personal or internal business purposes.
          </p>

          <h2 className="text-xl font-bold pt-8 text-white">4. User Content</h2>
          <p>
            You retain ownership of all intellectual property rights in your User Content.
          </p>
          <p>
            To provide and improve the Service, we need a license to your User Content. By submitting, posting, or displaying User Content on or through the Service, you grant UseIt a worldwide, non-exclusive, royalty-free, sublicensable license to use, copy, reproduce, process, adapt, modify, publish, transmit, display, and distribute such User Content in any and all media or distribution methods. This license authorizes us to make your User Content available to the rest of the world and to let others do the same, solely for the purpose of operating, developing, providing, and improving the Service.
          </p>
          <p>
            You represent and warrant that you have all the rights, power, and authority necessary to grant the rights granted herein to any User Content that you submit.
          </p>

          <h2 className="text-xl font-bold pt-8 text-white">5. Acceptable Use and Prohibited Conduct</h2>
          <p>You agree not to misuse the Service or help anyone else do so. You agree not to:</p>
          <ul className="list-disc list-inside space-y-2 mt-2">
            <li>Probe, scan, or test the vulnerability of any system or network;</li>
            <li>Breach or otherwise circumvent any security or authentication measures;</li>
            <li>Access, tamper with, or use non-public areas of the Service;</li>
            <li>Interfere with or disrupt any user, host, or network, for example by sending a virus, overloading, flooding, spamming, or mail-bombing any part of the Services;</li>
            <li>Use the Service for any illegal or unauthorized purpose or engage in, encourage, or promote any illegal activity, or any activity that violates these Terms;</li>
            <li>Reverse engineer, decompile, or disassemble the Service or its underlying software;</li>
            <li>Use the Service to build a competitive product or service;</li>
            <li>Use the automation features to violate the terms of service of any third-party website or application;</li>
            <li>Use the Service to create workflows that perform malicious, unethical, or harmful actions.</li>
          </ul>

          <h2 className="text-xl font-bold pt-8 text-white">6. Fees, Payment, and Subscriptions</h2>
          <p>
            Certain features of the Service may require you to pay fees. All fees are in U.S. Dollars unless otherwise stated and are non-refundable.
          </p>
          <p><span className="font-semibold text-white">Subscriptions:</span> If you purchase a subscription, you will be billed in advance on a recurring, periodic basis (a "Billing Cycle"). Your subscription will automatically renew at the end of each Billing Cycle unless you cancel it through your account management page or by contacting us.</p>
          <p><span className="font-semibold text-white">Price Changes:</span> We may change the fees for the Service at any time. We will provide you with reasonable prior notice of any change in subscription fees to give you an opportunity to terminate your subscription before the change becomes effective.</p>
          <p><span className="font-semibold text-white">No Refunds:</span> Payments are non-refundable and there are no refunds or credits for partially used periods, except as required by law.</p>

          <h2 className="text-xl font-bold pt-8 text-white">7. Third-Party Services</h2>
          <p>
            The Service may contain links to or integrations with third-party websites, products, or services (such as OpenAI, Google, etc.). These third-party services are not under our control, and we are not responsible for their content, policies, or actions. Your use of third-party services is governed by their respective terms and privacy policies.
          </p>

          <h2 className="text-xl font-bold pt-8 text-white">8. Termination</h2>
          <p>
            You are free to stop using our Service at any time. We reserve the right to suspend or terminate your access to the Service with or without notice, at our discretion, if you violate these Terms. Upon termination, your license to use the Service will be revoked, and we may delete your account and User Content.
          </p>

          <h2 className="text-xl font-bold pt-8 text-white">9. Indemnification</h2>
          <p>
            You agree to indemnify and hold harmless UseIt and its officers, directors, employees, and agents from and against any and all claims, liabilities, damages, losses, and expenses, including reasonable legal and accounting fees, arising out of or in any way connected with (i) your access to or use of the Service, (ii) your User Content, (iii) your violation of these Terms, or (iv) any actions performed by automated workflows you create using the Service.
          </p>

          <h2 className="text-xl font-bold pt-8 text-white">10. Disclaimers and No Warranties</h2>
          <p>
            THE SERVICE IS PROVIDED "AS IS" AND "AS AVAILABLE" WITHOUT WARRANTIES OF ANY KIND, EITHER EXPRESS OR IMPLIED, INCLUDING, BUT NOT LIMITED TO, IMPLIED WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, AND NON-INFRINGEMENT.
          </p>
          <p>
            USEIT MAKES NO WARRANTY THAT THE SERVICE WILL MEET YOUR REQUIREMENTS OR BE AVAILABLE ON AN UNINTERRUPTED, SECURE, OR ERROR-FREE BASIS. DUE TO THE NATURE OF ARTIFICIAL INTELLIGENCE AND AUTOMATION, USEIT DOES NOT WARRANT THAT THE GENERATED WORKFLOWS WILL BE ACCURATE, COMPLETE, OR RELIABLE. YOU ARE SOLELY RESPONSIBLE FOR REVIEWING, TESTING, AND VALIDATING ANY AUTOMATIONS BEFORE USE.
          </p>

          <h2 className="text-xl font-bold pt-8 text-white">11. Limitation of Liability</h2>
          <p>
            TO THE MAXIMUM EXTENT PERMITTED BY LAW, IN NO EVENT WILL USEIT, ITS AFFILIATES, AGENTS, DIRECTORS, OR EMPLOYEES BE LIABLE FOR ANY INDIRECT, PUNITIVE, INCIDENTAL, SPECIAL, CONSEQUENTIAL, OR EXEMPLARY DAMAGES, INCLUDING DAMAGES FOR LOSS OF PROFITS, GOODWILL, OR DATA, ARISING OUT OF THE USE OF, OR INABILITY TO USE, THE SERVICE.
          </p>
          <p>
            IN NO EVENT SHALL USEIT'S AGGREGATE LIABILITY FOR ALL CLAIMS RELATING TO THE SERVICE EXCEED THE GREATER OF ONE HUNDRED U.S. DOLLARS ($100) OR THE AMOUNTS YOU PAID TO USEIT IN THE 12 MONTHS PRECEDING THE CLAIM.
          </p>

          <h2 className="text-xl font-bold pt-8 text-white">12. Governing Law and Dispute Resolution</h2>
          <p>
            These Terms shall be governed by the laws of the State of Delaware, United States, without regard to its conflict of law principles.
          </p>
          <p>
            Any dispute arising from these Terms will be resolved through final and binding arbitration, rather than in court, except that you may assert claims in small claims court if your claims qualify.
          </p>

          <h2 className="text-xl font-bold pt-8 text-white">13. General Terms</h2>
          <p><span className="font-semibold text-white">Entire Agreement:</span> These Terms constitute the entire and exclusive agreement between UseIt and you regarding the Service, and supersede and replace any prior agreements.</p>
          <p><span className="font-semibold text-white">Severability:</span> If any provision of these Terms is held to be invalid or unenforceable, that provision will be enforced to the maximum extent permissible and the other provisions of these Terms will remain in full force and effect.</p>
          <p><span className="font-semibold text-white">No Waiver:</span> Our failure to enforce any right or provision of these Terms will not be considered a waiver of those rights.</p>
          <p><span className="font-semibold text-white">Changes to Terms:</span> We may revise these Terms from time to time. We will notify you of material revisions, for example via a service notification or an email to the address associated with your account. By continuing to access or use the Service after those revisions become effective, you agree to be bound by the revised Terms.</p>

          <h2 className="text-xl font-bold pt-8 text-white">14. Contact Information</h2>
          <p>
            If you have any questions about these Terms, please contact us at:
          </p>
          <a href="mailto:support@useit.im" className="text-orange-500 hover:underline">support@useit.im</a>
        </div>
      </main>

      {/* Footer */}
      <footer className="border-t border-white/5 py-8">
        <div className="max-w-5xl mx-auto px-6 text-center">
          <p className="text-xs text-white/30">&copy; {new Date().getFullYear()} UseIt. All rights reserved.</p>
        </div>
      </footer>
    </div>
  );
}
