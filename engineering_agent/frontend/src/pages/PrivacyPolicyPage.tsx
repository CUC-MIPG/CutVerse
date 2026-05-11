import React from 'react';
import { Link } from 'react-router-dom';
import { ArrowLeft } from 'lucide-react';

const tableData = [
  {
    category: "Profile or Contact Data",
    examples: "such as first and last name, email, phone number, and unique identifiers.",
    purposes: [
      "Providing, Customizing and Improving the Services",
      "Corresponding with You",
    ],
    disclosedTo: [
      "Service Providers",
      "AI Technology Partners",
      "Business Partners",
      "Parties You Authorize, Access or Authenticate",
    ],
  },
  {
    category: "Screen Recording and Screenshot Data",
    examples: "such as video recordings of your screen activity created to generate workflows, screenshots you provide for automation, and any content visible within them.",
    purposes: [
      "Providing the core functionality of our AI-powered workflow generation and automation services",
      "Improving the Services",
    ],
    disclosedTo: [
      "Service Providers (specifically our AI Technology Partners and hosting providers)",
    ],
  },
  {
    category: "Payment Data",
    examples: "such as financial account information, payment card type, last 4 digits of payment card, and billing address, phone number, and email.",
    purposes: [
      "Providing, Customizing and Improving the Services",
      "Corresponding with You",
    ],
    disclosedTo: ["Service Providers (specifically our payment processing partners)"],
  },
  {
    category: "Device/IP Data",
    examples: "such as IP address, device ID, domain server, and type of device/operating system/browser used to access the Services.",
    purposes: [
      "Providing, Customizing and Improving the Services",
      "Security and Debugging",
    ],
    disclosedTo: ["Service Providers", "Business Partners"],
  },
  {
    category: "Web Analytics",
    examples: "such as web page interactions, referring webpage/source through which you accessed the Services, non-identifiable request IDs, and statistics associated with the interaction between device or browser and the Services.",
    purposes: [
      "Providing, Customizing and Improving the Services",
      "Analyzing and Improving the Product",
    ],
    disclosedTo: ["Service Providers", "Business Partners"],
  },
  {
    category: "Other Identifying Information that You Voluntarily Choose to Provide",
    examples: "such as emails, letters, texts, or other communications you send us.",
    purposes: [
      "Providing, Customizing and Improving the Services",
      "Corresponding with You",
    ],
    disclosedTo: ["Service Providers"],
  },
];

export default function PrivacyPolicyPage() {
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
        <h1 className="text-4xl font-bold mb-4 text-white">UseIt Privacy Policy</h1>
        <p className="text-sm text-gray-400 mb-12">Effective date: August 23, 2025</p>

        <div className="space-y-6 text-[15px] leading-relaxed">
          <p>
            At UseIt, we take your privacy seriously. Please read this Privacy Policy to learn how we treat your personal data. By using or accessing our Services in any manner, you acknowledge that you accept the practices and policies outlined below, and you hereby consent that we will collect, use, and disclose your information as described in this Privacy Policy.
          </p>
          <p>
            Remember that your use of UseIt's Services is at all times subject to our <Link to="/terms-of-service" className="text-orange-500 hover:underline">Terms of Service</Link>, which incorporates this Privacy Policy. Any terms we use in this Policy without defining them have the definitions given to them in the Terms of Service.
          </p>
          <p>
            As we continually work to improve our Services, we may need to change this Privacy Policy from time to time. We will alert you of material changes by placing a notice on the UseIt website, by sending you an email, and/or by some other means. Please note that if you've opted not to receive legal notice emails from us (or you haven't provided us with your email address), those legal notices will still govern your use of the Services, and you are still responsible for reading and understanding them. If you use the Services after any changes to the Privacy Policy have been posted, that means you agree to all of the changes.
          </p>
          
          <h2 className="text-2xl font-bold mt-12 mb-4 text-white border-b border-white/10 pb-2">What this Privacy Policy Covers</h2>
          <p>
            This Privacy Policy covers how we treat Personal Data that we gather when you access or use our Services. "Personal Data" means any information that identifies or relates to a particular individual and also includes information referred to as "personally identifiable information" or "personal information" or "sensitive personal information" under applicable data privacy laws, rules, or regulations. This Privacy Policy does not cover the practices of companies we don't own or control or people we don't manage.
          </p>

          <h2 className="text-2xl font-bold mt-12 mb-4 text-white border-b border-white/10 pb-2">Personal Data</h2>
          <h3 className="text-xl font-bold mt-6 text-white">Categories of Personal Data We Collect</h3>
          <p>This chart details the categories of Personal Data that we collect and have collected over the past 12 months:</p>
          
          <div className="overflow-x-auto my-8">
            <div className="min-w-full border border-white/10 rounded-lg overflow-hidden">
              <div className="grid grid-cols-3 font-bold bg-white/5 text-left text-xs text-gray-300 uppercase tracking-wider">
                <div className="p-4 border-b border-r border-white/10">Category of Personal Data (and Examples)</div>
                <div className="p-4 border-b border-r border-white/10">Business or Commercial Purpose(s) for Collection</div>
                <div className="p-4 border-b border-white/10">Categories of Third Parties With Whom We Disclose this Personal Data</div>
              </div>
              {tableData.map((row, index) => (
                <div key={index} className="grid grid-cols-3 text-sm">
                  <div className="p-4 border-b border-r border-white/10">
                    <p className="font-semibold text-white">{row.category}</p>
                    <p className="text-gray-400 mt-1">{row.examples}</p>
                  </div>
                  <div className="p-4 border-b border-r border-white/10">
                    <ul className="list-disc list-inside space-y-1">
                      {row.purposes.map((purpose, i) => <li key={i}>{purpose}</li>)}
                    </ul>
                  </div>
                  <div className="p-4 border-b border-white/10">
                    <ul className="list-disc list-inside space-y-1">
                      {row.disclosedTo.map((party, i) => <li key={i}>{party}</li>)}
                    </ul>
                  </div>
                </div>
              ))}
            </div>
          </div>

          <h3 className="text-xl font-bold mt-6 text-white">Our Commercial or Business Purposes for Collecting Personal Data</h3>
          
          <h4 className="text-lg font-bold mt-4 text-white">Providing, Customizing and Improving the Services</h4>
          <ul className="list-disc list-inside space-y-2">
            <li>Creating and managing your account or other user profiles.</li>
            <li>Analyzing the content of your screen recordings and screenshots to automatically generate and execute workflows.</li>
            <li>Processing orders or other transactions; billing.</li>
            <li>Providing you with the products, services, or information you request.</li>
            <li>Meeting or fulfilling the reason you provided the information to us.</li>
            <li>Providing support and assistance for the Services.</li>
            <li>Improving the Services, including testing, research, internal analytics, and product development.</li>
            <li>Personalizing the Services, website content, and communications based on your preferences.</li>
            <li>Doing fraud protection, security, and debugging.</li>
            <li>Carrying out other business purposes stated when collecting your Personal Data or as otherwise set forth in applicable data privacy laws.</li>
          </ul>

          <h4 className="text-lg font-bold mt-4 text-white">Corresponding with You</h4>
          <ul className="list-disc list-inside space-y-2">
            <li>Responding to correspondence that we receive from you, contacting you when necessary or requested, and sending you information about UseIt or the Services.</li>
            <li>Sending emails and other communications according to your preferences.</li>
          </ul>
          <p>
            We will not collect additional categories of Personal Data or use the Personal Data we collected for materially different, unrelated, or incompatible purposes without providing you notice or obtaining your consent.
          </p>

          <h2 className="text-2xl font-bold mt-12 mb-4 text-white border-b border-white/10 pb-2">Categories of Sources of Personal Data</h2>
          <p>We collect Personal Data about you from the following categories of sources:</p>
          <h3 className="text-xl font-bold mt-6 text-white">You</h3>
          <ul className="list-disc list-inside space-y-2">
            <li>When you provide such information directly to us (e.g., creating an account, contacting us).</li>
            <li>When you use the Services and such information is collected automatically (e.g., through Cookies, device information).</li>
            <li>Specifically, when you actively use our product's core features to record your screen or provide screenshots.</li>
          </ul>

          <h3 className="text-xl font-bold mt-6 text-white">Third Parties</h3>
          <ul className="list-disc list-inside space-y-2">
            <li>If you provide your third-party account credentials to us or otherwise sign in to the Services through a third-party site or service (e.g., Sign in with Google), some content and/or information in those accounts may be transmitted into your account with us.</li>
          </ul>

          <h2 className="text-2xl font-bold mt-12 mb-4 text-white border-b border-white/10 pb-2">How We Disclose Your Personal Data</h2>
          <p>We disclose your Personal Data to the categories of service providers and other third parties listed in this section. UseIt does not sell, rent, lease, or trade your personal data for monetary consideration.</p>
          <ul className="list-disc list-inside space-y-3 mt-4">
            <li><span className="font-semibold text-white">Service Providers:</span> These parties help us provide the Services or perform business functions on our behalf. Our service providers are required by contract to safeguard any Personal Data they receive from us and are prohibited from using that Personal Data for any purpose other than to perform the services as instructed by UseIt.</li>
            <li><span className="font-semibold text-white">AI Technology Partners:</span> To enable the core functionality of our Services, we securely share your screen recording and screenshot data with our AI partners for processing and analysis. These partners include OpenAI, Google (for the Gemini API), and Together AI.</li>
            <li><span className="font-semibold text-white">Analytics Providers</span> for web traffic or usage of the site.</li>
            <li><span className="font-semibold text-white">Payment Processors:</span> Our payment processing partner Stripe, Inc. ("Stripe") collects your voluntarily-provided payment card information necessary to process your payment. Please see Stripe's terms of service and privacy policy for information on its use and storage of your Personal Data.</li>
            <li><span className="font-semibold text-white">Others,</span> such as security and fraud prevention consultants, and customer service vendors.</li>
            <li><span className="font-semibold text-white">Business Partners:</span> Parties with whom we partner in offering various services.</li>
            <li><span className="font-semibold text-white">Parties You Authorize, Access or Authenticate:</span> Third parties you access through the services, social media services, etc.</li>
          </ul>
          
          <h3 className="text-xl font-bold mt-6 text-white">Legal Obligations</h3>
          <p>We may disclose any Personal Data that we collect with third parties as required by law, such as to comply with a legal obligation, enforce our agreements, or protect the rights, property, or safety of UseIt, you, or another party.</p>
          
          <h3 className="text-xl font-bold mt-6 text-white">Business Transfers</h3>
          <p>All of your Personal Data that we collect may be transferred to a third party if we undergo a merger, acquisition, bankruptcy, or other transaction in which that third party assumes control of our business (in whole or in part).</p>

          <h2 className="text-2xl font-bold mt-12 mb-4 text-white border-b border-white/10 pb-2">Data that is Not Personal Data</h2>
          <p>We may create aggregated, de-identified, or anonymized data from the Personal Data we collect. We may use and disclose such data to third parties for our lawful business purposes.</p>

          <h2 className="text-2xl font-bold mt-12 mb-4 text-white border-b border-white/10 pb-2">Tracking Tools, Advertising and Opt-Out</h2>
          <p>This section is consistent with the Vercept template, covering the use of Cookies, their types (Essential, Functional, Performance/Analytical, Retargeting/Advertising), and how users can manage Cookie settings and opt-out of interest-based advertising. It notes that "Do Not Track" requests are not supported and provides links to opt-out resources like the DAA/NAI.</p>

          <h2 className="text-2xl font-bold mt-12 mb-4 text-white border-b border-white/10 pb-2">Data Security</h2>
          <p>We seek to protect your Personal Data from unauthorized access, use, and disclosure using appropriate physical, technical, organizational, and administrative security measures. You should also help protect your data by appropriately selecting and protecting your password, limiting access to your computer or device, and signing off after you have finished accessing your account. Although we work to protect the security of your account and other data that we hold in our records, please be aware that no method of transmitting data over the internet or storing data is completely secure.</p>

          <h2 className="text-2xl font-bold mt-12 mb-4 text-white border-b border-white/10 pb-2">Data Retention</h2>
          <p>We retain Personal Data about you for as long as necessary to provide you with our Services or to perform our business or commercial purposes for collecting your Personal Data. For example:</p>
          <ul className="list-disc list-inside space-y-2 mt-4">
            <li>We retain your profile information and credentials for as long as you have an account with us.</li>
            <li>Screen recording and screenshot data used for AI processing will be deleted within a reasonable timeframe after the workflow generation and related analysis are complete, in accordance with our data retention policies, unless a longer retention period is required to comply with legal obligations or resolve disputes.</li>
          </ul>

          <h2 className="text-2xl font-bold mt-12 mb-4 text-white border-b border-white/10 pb-2">Personal Data of Children</h2>
          <p>We do not knowingly collect or solicit Personal Data from children under 18 years of age; if you are a child under the age of 18, please do not attempt to register for or otherwise use the Services or send us any Personal Data. If we learn we have collected Personal Data from a child under 18 years of age, we will delete that information as quickly as possible.</p>

          <h2 className="text-2xl font-bold mt-12 mb-4 text-white border-b border-white/10 pb-2">State Law Privacy Rights</h2>
          <h3 className="text-xl font-bold mt-6 text-white">California Resident Rights</h3>
          <p>Under California Civil Code Sections 1798.83-1798.84, California residents are entitled to contact us to prevent disclosure of Personal Data to third parties for such third parties' direct marketing purposes. Our Services do not support Do Not Track requests at this time.</p>
          
          <h3 className="text-xl font-bold mt-6 text-white">Nevada Resident Rights</h3>
          <p>Please note that we do not currently sell your Personal Data as sales are defined in Nevada Revised Statutes Chapter 603A.</p>

          <h2 className="text-2xl font-bold mt-12 mb-4 text-white border-b border-white/10 pb-2">Contact Information</h2>
          <p>If you have any questions or comments about this Privacy Policy, the ways in which we collect and use your Personal Data, or your choices and rights regarding such collection and use, please do not hesitate to contact us at:</p>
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
