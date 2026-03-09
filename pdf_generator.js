const puppeteer = require('puppeteer-core');
const path = require('path');
const fs = require('fs');

/**
 * Generate PDF from HTML template with dynamic data
 * @param {string} htmlPath - Path to HTML template
 * @param {string} outputPath - Path for output PDF
 * @param {Object} data - Data to populate in the template
 */
async function generatePDF(htmlPath, outputPath, data = {}) {
    // Read the HTML file
    let htmlContent = fs.readFileSync(htmlPath, 'utf8');
    
    // Replace placeholders in the HTML with data
    if (Object.keys(data).length > 0) {
        // Generate rows HTML if have row data
        if (data.rows && Array.isArray(data.rows)) {
            const rowsHtml = generateRowsHtml(data.rows);
            htmlContent = htmlContent.replace('{{rows_html}}', rowsHtml);
            
            // Generate color rows HTML
            const colorRowsHtml = generateColorRowsHtml(data.rows);
            htmlContent = htmlContent.replace('{{color_rows_html}}', colorRowsHtml);
            
            // Calculate totals
            let total = 0;
            let totalTtc = 0;
            const surcharge = data.surcharge || 0;
            
            data.rows.forEach(row => {
                const qty = parseFloat(row.qte) || 0;
                const price = parseFloat(row.prix) || 0;
                total += qty * price;
            });
            
            // Parse surcharge (remove $ and commas)
            const surchargeNum = typeof surcharge === 'string' 
                ? parseFloat(surcharge.replace(/[$,]/g, '')) || 0 
                : surcharge;
            totalTtc = total + surchargeNum;
            
            // Format totals - keep the $ sign from the data if present, otherwise format
            data.total = data.total || '$' + total.toLocaleString('en-US', {minimumFractionDigits: 2, maximumFractionDigits: 2}).replace(/,/g, ' ');
            data.surcharge = data.surcharge || '$' + surchargeNum.toLocaleString('en-US', {minimumFractionDigits: 2, maximumFractionDigits: 2}).replace(/,/g, ' ');
            data.total_ttc = data.total_ttc || '$' + totalTtc.toLocaleString('en-US', {minimumFractionDigits: 2, maximumFractionDigits: 2}).replace(/,/g, ' ');
        }
        
        // Check which template is being used based on filename
        const isConvertedTemplate = htmlPath.includes('BC 001 RT KNITS-converted');
        const isExactTemplate = htmlPath.includes('bon_commande_exact');
        
        if (isConvertedTemplate) {
            // Replace placeholders in BC 001 RT KNITS-converted.html
            // This template has static values that need to be replaced
            htmlContent = replaceStaticPlaceholders(htmlContent, data);
        } else if (isExactTemplate) {
            // Replace all placeholders for bon_commande_exact.html
            for (const [key, value] of Object.entries(data)) {
                const regex = new RegExp(`{{${key}}}`, 'g');
                htmlContent = htmlContent.replace(regex, value);
            }
            
            // Remove any remaining {{placeholders}} that weren't replaced
            htmlContent = htmlContent.replace(/\{\{[^}]+\}\}/g, '');
        } else {
            // Replace all placeholders for other templates
            for (const [key, value] of Object.entries(data)) {
                const regex = new RegExp(`{{${key}}}`, 'g');
                htmlContent = htmlContent.replace(regex, value);
            }
            
            // Remove any remaining {{placeholders}} that weren't replaced
            htmlContent = htmlContent.replace(/\{\{[^}]+\}\}/g, '');
        }
    }

    // Launch browser - try Chrome first, then Edge
    let browser;
    try {
        browser = await puppeteer.launch({
            headless: true,
            executablePath: 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',
            args: ['--no-sandbox', '--disable-setuid-sandbox']
        });
    } catch (e) {
        // Try Microsoft Edge as fallback
        try {
            browser = await puppeteer.launch({
                headless: true,
                executablePath: 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',
                args: ['--no-sandbox', '--disable-setuid-sandbox']
            });
        } catch (e2) {
            throw new Error('Could not find Chrome or Edge browser. Please install one of them.');
        }
    }

    const page = await browser.newPage();

    // Set viewport for A4 paper
    await page.setViewport({
        width: 595,
        height: 842,
        isLandscape: false
    });

    // Set content with proper base path for images
    const basePath = path.dirname(path.resolve(htmlPath));
    await page.setContent(htmlContent, {
        baseURL: `file://${basePath}/`,
        waitUntil: 'domcontentloaded'  // Faster than 'networkidle0'
    });

    // Skip waiting for images to speed up generation
    // Images will load asynchronously after PDF is generated

    // Generate PDF with exact A4 dimensions
    await page.pdf({
        path: outputPath,
        format: 'A4',
        printBackground: true,
        margin: {
            top: '0px',
            right: '0px',
            bottom: '0px',
            left: '0px'
        }
    });

    await browser.close();
    console.log(`PDF generated: ${outputPath}`);
    return outputPath;
}

/**
 * Replace static placeholders in BC 001 RT KNITS-converted.html
 */
function replaceStaticPlaceholders(htmlContent, data) {
    // Replace date (20/02/2026)
    htmlContent = htmlContent.replace(/(\d{2}\/\d{2}\/\d{4})/g, data.date || '20/02/2026');
    
    // Replace week (W08)
    htmlContent = htmlContent.replace(/W\d+/g, data.week || 'W08');
    
    // Replace supplier PO number (PO/2026/001 RTK)
    htmlContent = htmlContent.replace(/PO\/\d{4}\/\d+ RTK/g, data.po_no || 'PO/2026/001 RTK');
    
    // Replace supplier name
    htmlContent = htmlContent.replace(/(?:Fournisseur|Supplier)[^<]*<span[^>]*>(\w+[\s\w]*)<\/span>/g, (match, p1) => {
        return match.replace(p1, data.supplier_name || 'SUPPLIER');
    });
    
    // Replace supplier info
    htmlContent = htmlContent.replace(/<p class="s5">(\w+[\s\w]*)<b>PO No<\/b>:/g, (match, p1) => {
        return match.replace(p1, data.supplier_name || 'SUPPLIER');
    });
    
    // Replace email
    htmlContent = htmlContent.replace(/lucie\.vautrin\.ave@blueline\.mg/g, data.email || 'lucie.vautrin.ave@blueline.mg');
    
    // Replace client
    htmlContent = htmlContent.replace(/<b>Client :<\/b> (\w+)/g, (match, p1) => {
        return match.replace(p1, data.client || 'SB');
    });
    
    // Replace delivery date
    htmlContent = htmlContent.replace(/Date Livraison[^:]*: <span[^>]*>S\d+<\/span>/g, (match) => {
        return match.replace(/S\d+/g, data.delivery_date || 'S14');
    });
    
    // Replace payment terms
    htmlContent = htmlContent.replace(/Termes de Paiement[^:]*:([^\n<]+)/g, (match, p1) => {
        return match.replace(p1, ' ' + (data.payment_terms || "50% à la commande 50% avant livraison"));
    });
    
    // Replace totals
    htmlContent = htmlContent.replace(/\$[\d\s]+(?=\<\/p\>)/g, (match) => {
        return data.total || match;
    });
    
    return htmlContent;
}

/**
 * Generate HTML for table rows - matching exact template format
 * Uses total_ligne from row data (already rounded to 2 decimal places)
 */
function generateRowsHtml(rows) {
    let html = '';
    let rowNum = 1;
    
    rows.forEach((row) => {
        const qty = parseFloat(row.qte) || 0;
        const price = parseFloat(row.prix) || 0;
        
        // Use total_ligne if provided (already rounded), otherwise calculate
        let total;
        if (row.total_ligne !== undefined && row.total_ligne !== null) {
            total = parseFloat(row.total_ligne);
        } else {
            // Fallback: calculate and round to 2 decimal places
            total = round(qty * price, 2);
        }
        
        // Format values to match template style
        const qtyStr = qty.toFixed(2).replace('.', ',');
        const priceStr = price.toFixed(2);
        const totalStr = total.toLocaleString('en-US', {minimumFractionDigits: 2, maximumFractionDigits: 2}).replace(/,/g, ' ');
        
        html += `
        <tr style="height:17pt">
            <td style="width:35pt;border-top-style:solid;border-top-width:1pt;border-left-style:solid;border-left-width:1pt;border-bottom-style:solid;border-bottom-width:1pt;border-right-style:solid;border-right-width:1pt">
                <p class="s8" style="padding-top: 3pt;padding-left: 1pt;text-indent: 0pt;text-align: right;">${rowNum}</p>
            </td>
            <td style="width:54pt;border-top-style:solid;border-top-width:1pt;border-left-style:solid;border-left-width:1pt;border-bottom-style:solid;border-bottom-width:1pt;border-right-style:solid;border-right-width:1pt">
                <p class="s8" style="padding-top: 3pt;padding-left: 1pt;text-indent: 0pt;text-align: center;">${row.ref || ''}</p>
            </td>
            <td style="width:108pt;border-top-style:solid;border-top-width:1pt;border-left-style:solid;border-left-width:1pt;border-bottom-style:solid;border-bottom-width:1pt;border-right-style:solid;border-right-width:1pt">
                <p class="s8" style="padding-top: 3pt;text-indent: 0pt;text-align: center;">${row.description || ''}</p>
            </td>
            <td style="width:69pt;border-top-style:solid;border-top-width:1pt;border-left-style:solid;border-left-width:1pt;border-bottom-style:solid;border-bottom-width:1pt;border-right-style:solid;border-right-width:1pt">
                <p class="s8" style="padding-left: 10pt;text-indent: 0pt;text-align: left;">${row.couleur || ''}</p>
            </td>
            <td style="width:69pt;border-top-style:solid;border-top-width:1pt;border-left-style:solid;border-left-width:1pt;border-bottom-style:solid;border-bottom-width:1pt;border-right-style:solid;border-right-width:1pt">
                <p class="s8" style="padding-left: 10pt;text-indent: 0pt;text-align: left;">${row.code || ''}</p>
            </td>
            <td style="width:52pt;border-top-style:solid;border-top-width:1pt;border-left-style:solid;border-left-width:1pt;border-bottom-style:solid;border-bottom-width:1pt;border-right-style:solid;border-right-width:1pt">
                <p class="s8" style="padding-top: 3pt;padding-left: 1pt;text-indent: 0pt;text-align: center;">${qtyStr}</p>
            </td>
            <td style="width:52pt;border-top-style:solid;border-top-width:1pt;border-left-style:solid;border-left-width:1pt;border-bottom-style:solid;border-bottom-width:1pt;border-right-style:solid;border-right-width:1pt">
                <p class="s8" style="padding-top: 3pt;padding-left: 1pt;text-indent: 0pt;text-align: center;">${row.unite || 'KG'}</p>
            </td>
            <td style="width:53pt;border-top-style:solid;border-top-width:1pt;border-left-style:solid;border-left-width:1pt;border-bottom-style:solid;border-bottom-width:1pt;border-right-style:solid;border-right-width:1pt">
                <p class="s8" style="padding-top: 3pt;text-indent: 0pt;text-align: right;">$${priceStr}</p>
            </td>
            <td style="width:64pt;border-top-style:solid;border-top-width:1pt;border-left-style:solid;border-left-width:1pt;border-bottom-style:solid;border-bottom-width:1pt;border-right-style:solid;border-right-width:1pt">
                <p class="s8" style="padding-top: 3pt;text-indent: 0pt;text-align: right;">$${totalStr}</p>
            </td>
        </tr>`;
        rowNum++;
    });
    
    return html;
}

/**
 * Helper function to round to 2 decimal places
 */
function round(value, decimals) {
    return Math.round(value * Math.pow(10, decimals)) / Math.pow(10, decimals);
}

/**
 * Generate HTML for color table rows
 */
function generateColorRowsHtml(rows) {
    const colors = [...new Set(rows.map(r => r.couleur).filter(c => c))];
    
    let html = '';
    colors.forEach(couleur => {
        html += `
        <tr style="height:10pt">
            <td style="width:89pt;border-top-style:solid;border-top-width:1pt;border-left-style:solid;border-left-width:1pt;border-bottom-style:solid;border-bottom-width:1pt;border-right-style:solid;border-right-width:1pt">
                <p style="text-indent: 0pt;text-align: left;">${couleur}</p>
            </td>
            <td style="width:43pt;border-top-style:solid;border-top-width:1pt;border-left-style:solid;border-left-width:1pt;border-bottom-style:solid;border-bottom-width:1pt;border-right-style:solid;border-right-width:1pt">
                <p style="text-indent: 0pt;text-align: left;"><br /></p>
            </td>
            <td style="width:65pt;border-top-style:solid;border-top-width:1pt;border-left-style:solid;border-left-width:1pt;border-bottom-style:solid;border-bottom-width:1pt;border-right-style:solid;border-right-width:1pt">
                <p style="text-indent: 0pt;text-align: left;"><br /></p>
            </td>
            <td style="width:69pt;border-top-style:solid;border-top-width:1pt;border-left-style:solid;border-left-width:1pt;border-bottom-style:solid;border-bottom-width:1pt;border-right-style:solid;border-right-width:1pt">
                <p style="text-indent: 0pt;text-align: left;"><br /></p>
            </td>
            <td style="width:69pt;border-top-style:solid;border-top-width:1pt;border-left-style:solid;border-left-width:1pt;border-bottom-style:solid;border-bottom-width:1pt;border-right-style:solid;border-right-width:1pt">
                <p style="text-indent: 0pt;text-align: left;"><br /></p>
            </td>
            <td style="width:52pt;border-top-style:solid;border-top-width:1pt;border-left-style:solid;border-left-width:1pt;border-bottom-style:solid;border-bottom-width:1pt;border-right-style:solid;border-right-width:1pt">
                <p style="text-indent: 0pt;text-align: left;"><br /></p>
            </td>
        </tr>`;
    });
    
    return html || '<tr><td colspan="6"></td></tr>';
}

// Main execution
const args = process.argv.slice(2);

if (args.length === 0) {
    // Default: generate from template with sample data
    const htmlPath = path.join(__dirname, 'templates', 'bon_commande_exact.html');
    const outputPath = path.join(__dirname, 'output', 'bon_commande_exact.pdf');
    
    // Ensure output directory exists
    const outputDir = path.dirname(outputPath);
    if (!fs.existsSync(outputDir)) {
        fs.mkdirSync(outputDir, { recursive: true });
    }
    
    // Sample data for testing
    const sampleData = {
        email: 'lucie.vautrin.ave@blueline.mg',
        date: '20/02/2026',
        week: 'W08',
        supplier_name: 'RT KNITS',
        po_no: 'PO/2026/001 RTK',
        supplier_address_line1: 'Peupliers Avenue',
        of_no: '',
        supplier_address_line2: '11123 Pointe aux Sables',
        devise: 'USD',
        supplier_country: 'REP. OF MAURITIUS',
        client: 'SB',
        contact_name: 'Brinda JOORIAH',
        contact_email: 'brinda.jooriah@rtkshare.com',
        delivery_date: 'S14',
        payment_terms: '50% à la commande 50% avant livraison',
        validation_text: 'Dept. Achat NLM Le : 24-fevr-26',
        approver_name: 'Eliane RASOLOMANGA',
        surcharge: 0,
        rows: [
            { ref: 'JER 10013', description: 'JERSEY 100% COTON 185G', couleur: 'BEIGE CLAIR', code: 'L/R/3/64194D MEDIUM', qte: 150, prix: 7.71, unite: 'KG' },
            { ref: 'JER 10032', description: 'RIB 1X1 COTON 100% 250G', couleur: 'BEIGE CLAIR', code: 'L/R/3/64194D MEDIUM', qte: 7.5, prix: 7.40, unite: 'KG' },
            { ref: 'JER 10013', description: 'JERSEY 100% COTON 185G', couleur: 'BLANC', code: 'L/WH/C/59801', qte: 400, prix: 7.51, unite: 'KG' },
            { ref: 'JER 10032', description: 'RIB 1X1 COTON 100% 250G', couleur: 'BLANC', code: 'L/WH/C/59801', qte: 20, prix: 7.21, unite: 'KG' },
            { ref: 'JER 10013', description: 'JERSEY 100% COTON 185G', couleur: 'MARINE', code: 'E/R/BN/7/60500A EXTRA DARK', qte: 400, prix: 8.25, unite: 'KG' },
            { ref: 'JER 10032', description: 'RIB 1X1 COTON 100% 250G', couleur: 'MARINE', code: 'E/R/BN/7/60500A EXTRA DARK', qte: 20, prix: 7.94, unite: 'KG' },
            { ref: 'JER 10013', description: 'JERSEY 100% COTON 185G', couleur: 'FUSCHIA', code: 'M/R/RD/3/62300B DARK', qte: 300, prix: 7.90, unite: 'KG' },
            { ref: 'JER 10032', description: 'RIB 1X1 COTON 100% 250G', couleur: 'FUSCHIA', code: 'M/R/RD/3/62300B DARK', qte: 15, prix: 7.60, unite: 'KG' },
            { ref: 'JER 10013', description: 'JERSEY 100% COTON 185G', couleur: 'NOIR', code: 'BLK/R/BL/59858 EXTRA DARK', qte: 300, prix: 8.25, unite: 'KG' },
            { ref: 'JER 10032', description: 'RIB 1X1 COTON 100% 250G', couleur: 'NOIR', code: 'BLK/R/BL/59858 EXTRA DARK', qte: 15, prix: 7.94, unite: 'KG' }
        ]
    };
    
    generatePDF(htmlPath, outputPath, sampleData).catch(console.error);
} else if (args.length >= 2) {
    // Custom HTML input and PDF output
    const htmlPath = args[0];
    const outputPath = args[1];
    const data = args[2] ? JSON.parse(args[2]) : {};
    
    generatePDF(htmlPath, outputPath, data).catch(console.error);
}

module.exports = { generatePDF };

